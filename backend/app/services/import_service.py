"""
APKG Batch Import Service.
Performs high-speed bulk ingestion of 50,000+ cards into PostgreSQL/SQLite
with real-time progress tracking, audio-tag stripping, and per-user isolation.
"""

import os
import re
import tempfile
import uuid
import hashlib
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from ..models.user import User
from ..models.deck import Deck, DeckConfig
from ..models.notetype import Notetype, NotetypeField, NotetypeTemplate
from ..models.card import Note, Card
from ..anki_core.importer import ApkgImporter
from ..core.config import settings
from ..core.cache import cache_store

_IMPORT_JOB_PREFIX = "memora:import_job:"
_IMPORT_JOB_TTL = 3600

# Global dictionary tracking active import job statuses
# job_id -> {user_id, status, progress_percent, total_cards, imported_cards, imported_decks, imported_notetypes, error_message}
import_jobs: Dict[str, Dict[str, Any]] = {}

_SOUND_TAG_RE = re.compile(r"\[sound:[^\]]*\]", re.IGNORECASE)


def _strip_audio_tags(fields: list[str]) -> list[str]:
    """Strip [sound:...] markers from imported fields (audio is disabled system-wide)."""
    return [_SOUND_TAG_RE.sub("", val).strip() if val else "" for val in fields]


def _new_entity_id() -> int:
    """Generate a fresh 13-digit primary key."""
    return int(str(uuid.uuid4().int)[:13])


def _remap_id(user_id: str, original_id: int) -> int:
    """
    Deterministically derive a per-account primary key from an .apkg id.
    The mapping is stable for a given (user, original id) pair, so importing
    the same file twice updates the same rows instead of duplicating them.
    """
    digest = hashlib.md5(f"{user_id}:{original_id}".encode("utf-8")).hexdigest()
    return 100_000_000_0000 + int(digest[:13], 16) % 8_999_999_999_999


class ImportService:

    @staticmethod
    def get_job_status(job_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        info = import_jobs.get(job_id)
        if info is None:
            return None
        if user_id and info.get("user_id") and info.get("user_id") != user_id:
            return None
        return info

    @staticmethod
    async def get_job_status_async(job_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        info = import_jobs.get(job_id)
        if info is None:
            info = await cache_store.get_json(f"{_IMPORT_JOB_PREFIX}{job_id}")
        if info is None:
            return None
        if user_id and info.get("user_id") and info.get("user_id") != user_id:
            return None
        return info

    @staticmethod
    async def _sync_job(job_id: str) -> None:
        info = import_jobs.get(job_id)
        if info is not None:
            await cache_store.set_json(f"{_IMPORT_JOB_PREFIX}{job_id}", info, ttl_seconds=_IMPORT_JOB_TTL)

    @staticmethod
    async def process_apkg_import(
        file_path: str,
        user_id: str,
        job_id: str,
        db: AsyncSession,
        cleanup_file: bool = False,
    ):
        """Asynchronous worker that imports .apkg into user account."""
        import_jobs[job_id] = {
            "job_id": job_id,
            "user_id": user_id,
            "status": "processing",
            "progress_percent": 5,
            "total_cards": 0,
            "imported_cards": 0,
            "imported_decks": 0,
            "imported_notetypes": 0,
            "error_message": None,
        }
        await ImportService._sync_job(job_id)

        try:
            user = await db.get(User, user_id)
            prefer_fsrs = (user.preferred_scheduler == "fsrs") if user else True
            default_cfg = (
                await db.execute(select(DeckConfig).where(DeckConfig.user_id == user_id).limit(1))
            ).scalars().first()
            if default_cfg is None:
                default_cfg = DeckConfig(
                    user_id=user_id,
                    name="Mặc định",
                    fsrs_enabled=prefer_fsrs,
                )
                db.add(default_cfg)
                await db.flush()

            with ApkgImporter(file_path) as importer:
                meta = importer.get_metadata()
                total_cards = meta.total_cards_count
                import_jobs[job_id]["total_cards"] = total_cards

                # 1. Import Decks
                existing_deck_stmt = select(Deck.id).where(Deck.user_id == user_id)
                res = await db.execute(existing_deck_stmt)
                existing_deck_ids = set(res.scalars().all())

                # Avoid importing an empty placeholder "Default" deck when real decks exist
                has_non_default = any(d.name != "Default" for d in meta.decks)
                deck_id_map: Dict[int, int] = {}
                imported_deck_count = 0
                for d in meta.decks:
                    new_id = _remap_id(user_id, d.id)
                    deck_id_map[d.id] = new_id
                    if d.name == "Default" and has_non_default and d.id == 1:
                        continue
                    if new_id not in existing_deck_ids:
                        new_deck = Deck(
                            id=new_id,
                            user_id=user_id,
                            config_id=default_cfg.id,
                            name=d.name,
                            description=d.description or "",
                        )
                        db.add(new_deck)
                        existing_deck_ids.add(new_id)
                        imported_deck_count += 1
                await db.commit()
                import_jobs[job_id]["imported_decks"] = imported_deck_count or len(meta.decks)
                import_jobs[job_id]["progress_percent"] = 15
                await ImportService._sync_job(job_id)

                # 2. Import Notetypes
                existing_nt_stmt = select(Notetype.id).where(Notetype.user_id == user_id)
                res = await db.execute(existing_nt_stmt)
                existing_nt_ids = set(res.scalars().all())

                notetype_id_map: Dict[int, int] = {}
                for m in meta.notetypes:
                    new_nt_id = _remap_id(user_id, m.id)
                    if new_nt_id not in existing_nt_ids:
                        new_nt = Notetype(
                            id=new_nt_id,
                            user_id=user_id,
                            name=m.name,
                            css=m.css,
                        )
                        db.add(new_nt)
                        for fld in m.fields:
                            db.add(
                                NotetypeField(
                                    notetype_id=new_nt_id,
                                    name=fld.name,
                                    ord=fld.ord,
                                )
                            )
                        for tmpl in m.templates:
                            db.add(
                                NotetypeTemplate(
                                    notetype_id=new_nt_id,
                                    name=tmpl.name,
                                    ord=tmpl.ord,
                                    qfmt=tmpl.qfmt,
                                    afmt=tmpl.afmt,
                                )
                            )
                        existing_nt_ids.add(new_nt_id)
                    notetype_id_map[m.id] = new_nt_id
                await db.commit()
                import_jobs[job_id]["imported_notetypes"] = len(meta.notetypes)
                import_jobs[job_id]["progress_percent"] = 25
                await ImportService._sync_job(job_id)

                # 3. Import Notes in Batches (strip [sound:...] markers)
                existing_note_stmt = select(Note.id).where(Note.user_id == user_id)
                res = await db.execute(existing_note_stmt)
                existing_note_ids = set(res.scalars().all())

                note_id_map: Dict[int, int] = {}
                for note_batch in importer.iter_notes(batch_size=5000):
                    note_objs = []
                    for n in note_batch:
                        new_note_id = _remap_id(user_id, n.id)
                        if new_note_id not in existing_note_ids:
                            note_objs.append(
                                Note(
                                    id=new_note_id,
                                    user_id=user_id,
                                    notetype_id=notetype_id_map.get(n.notetype_id, n.notetype_id),
                                    guid=str(uuid.uuid4()),
                                    fields=_strip_audio_tags(n.fields),
                                    tags=n.tags,
                                )
                            )
                            existing_note_ids.add(new_note_id)
                        note_id_map[n.id] = new_note_id
                    if note_objs:
                        db.add_all(note_objs)
                        await db.commit()

                import_jobs[job_id]["progress_percent"] = 60
                await ImportService._sync_job(job_id)

                # 4. Import Cards in Batches
                existing_card_stmt = select(Card.id).where(Card.user_id == user_id)
                res = await db.execute(existing_card_stmt)
                existing_card_ids = set(res.scalars().all())

                imported_count = 0
                for card_batch in importer.iter_cards(batch_size=5000):
                    card_objs = []
                    for c in card_batch:
                        new_card_id = _remap_id(user_id, c.id)
                        target_deck_id = deck_id_map.get(c.deck_id, c.deck_id)
                        # Ensure target deck exists if cards reference Default deck (id=1)
                        if target_deck_id not in existing_deck_ids:
                            db.add(
                                Deck(
                                    id=target_deck_id,
                                    user_id=user_id,
                                    config_id=default_cfg.id,
                                    name="Default",
                                    description="",
                                )
                            )
                            existing_deck_ids.add(target_deck_id)
                            await db.flush()
                        if new_card_id not in existing_card_ids:
                            card_objs.append(
                                Card(
                                    id=new_card_id,
                                    user_id=user_id,
                                    note_id=note_id_map.get(c.note_id, c.note_id),
                                    deck_id=target_deck_id,
                                    ord=c.ord,
                                    type=c.type,
                                    queue=c.queue,
                                    due=c.due,
                                    ivl=c.interval,
                                    factor=c.factor,
                                    reps=c.reps,
                                    lapses=c.lapses,
                                )
                            )
                            existing_card_ids.add(new_card_id)
                    if card_objs:
                        db.add_all(card_objs)
                        await db.commit()
                        imported_count += len(card_objs)
                        import_jobs[job_id]["imported_cards"] = imported_count
                        pct = 60 + int((imported_count / max(1, total_cards)) * 35)
                        import_jobs[job_id]["progress_percent"] = min(95, pct)
                        await ImportService._sync_job(job_id)

                # 5. Extract non-audio media (images)
                user_media_dir = os.path.join(settings.MEDIA_DIR, user_id)
                importer.extract_media_files(user_media_dir, skip_audio=True)

                import_jobs[job_id]["progress_percent"] = 100
                import_jobs[job_id]["status"] = "completed"
                await ImportService._sync_job(job_id)
                await cache_store.delete(f"memora:stats_overview:{user_id}")

        except Exception as e:
            import_jobs[job_id]["status"] = "failed"
            import_jobs[job_id]["error_message"] = str(e)
            await ImportService._sync_job(job_id)
        finally:
            if cleanup_file and file_path.startswith(tempfile.gettempdir()) and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception:
                    pass

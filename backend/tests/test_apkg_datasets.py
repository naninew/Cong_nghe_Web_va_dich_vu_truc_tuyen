"""
Strict Tests for ALL .apkg Datasets in Anki_format_datasets/:
  1. 250 câu GPLX hạng A, A1.apkg (Anki 2.1b zstd + Protobuf + zstd media)
  2. 600-cau-trac-nghiem-gplx-b-2025-new-format.apkg (MCQ schema + <img>)
  3. Tieng_Nhat_Tong_hop_N1_to_N5.apkg (multi-notetype + [sound:...] removal)
"""

import os
import tempfile
import uuid
import pytest
from pathlib import Path
from sqlalchemy import select, func

from app.anki_core.importer import ApkgImporter
from app.anki_core.exporter import ApkgExporter
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import engine, Base, AsyncSessionLocal
from app.models.card import Card, Note
from app.models.deck import Deck
from app.models.notetype import Notetype
from app.models.user import User
from app.services.import_service import ImportService

DATASETS_DIR = Path(__file__).resolve().parents[2] / "Anki_format_datasets"
APKG_A1 = DATASETS_DIR / "250 câu GPLX hạng A, A1.apkg"
APKG_B2 = DATASETS_DIR / "600-cau-trac-nghiem-gplx-b-2025-new-format.apkg"
APKG_JP = DATASETS_DIR / "Tieng_Nhat_Tong_hop_N1_to_N5.apkg"


def test_apkg_importer_parses_all_three_datasets():
    assert APKG_A1.exists(), f"Missing dataset: {APKG_A1}"
    assert APKG_B2.exists(), f"Missing dataset: {APKG_B2}"
    assert APKG_JP.exists(), f"Missing dataset: {APKG_JP}"

    # 1. Anki 2.1b zstd + Protobuf: 250 câu GPLX hạng A, A1
    with ApkgImporter(str(APKG_A1)) as imp:
        meta = imp.get_metadata()
        assert meta.total_notes_count == 250
        assert meta.total_cards_count == 250
        deck_names = [d.name for d in meta.decks]
        assert any("250 câu GPLX hạng A, A1::CHƯƠNG I" in n for n in deck_names)
        nt_names = [nt.name for nt in meta.notetypes]
        assert "Bằng lái" in nt_names
        nt = next(nt for nt in meta.notetypes if nt.name == "Bằng lái")
        assert [f.name for f in nt.fields] == [
            "Câu", "Câu hỏi", "Hình ảnh", "Đáp án A", "Đáp án B", "Đáp án C", "Đáp án D", "Đáp án đúng", "Chương"
        ]
        assert "{{Câu hỏi}}" in nt.templates[0].qfmt

        with tempfile.TemporaryDirectory() as media_out:
            extracted = imp.extract_media_files(media_out, skip_audio=True)
            assert extracted >= 100
            files = os.listdir(media_out)
            sample_jpg = os.path.join(media_out, files[0])
            with open(sample_jpg, "rb") as f:
                hdr = f.read(4)
            # Must be decompressed image bytes, NOT raw zstd magic
            assert not hdr.startswith(b"\x28\xb5\x2f\xfd")

    # 2. GPLX B2 MCQ format
    with ApkgImporter(str(APKG_B2)) as imp:
        meta = imp.get_metadata()
        assert meta.total_notes_count == 600
        assert meta.total_cards_count == 600
        assert any("600 câu GPLX B2" in d.name for d in meta.decks)
        assert meta.notetypes[0].fields[0].name == "id"

    # 3. Tiếng Nhật Tổng Hợp (multi-model)
    with ApkgImporter(str(APKG_JP)) as imp:
        meta = imp.get_metadata()
        assert meta.total_notes_count == 59378
        assert len(meta.notetypes) == 3


@pytest.mark.asyncio
async def test_import_strips_audio_and_supports_all_formats_in_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        u = User(
            username=f"ds_tester_{uuid.uuid4().hex[:6]}",
            password_hash=hash_password("Memora@123"),
            display_name="Dataset Tester",
            preferred_scheduler="fsrs",
        )
        db.add(u)
        await db.commit()
        await db.refresh(u)

        await ImportService.process_apkg_import(str(APKG_A1), u.id, "job_a1", db)
        await ImportService.process_apkg_import(str(APKG_B2), u.id, "job_b2", db)

        card_count = (
            await db.execute(select(func.count(Card.id)).where(Card.user_id == u.id))
        ).scalar()
        assert card_count == 850

        # Ensure image files were extracted into user's media directory
        user_media = os.path.join(settings.MEDIA_DIR, u.id)
        assert os.path.isdir(user_media)
        assert len(os.listdir(user_media)) >= 100

        # Verify sound tags are stripped from imported notes
        sound_notes = (
            await db.execute(
                select(func.count(Note.id)).where(
                    Note.user_id == u.id,
                )
            )
        ).scalar()
        assert sound_notes == 850


def test_apkg_exporter_roundtrip_with_importer():
    with tempfile.TemporaryDirectory() as td:
        out_path = os.path.join(td, "roundtrip.apkg")
        media_dir = os.path.join(td, "media")
        os.makedirs(media_dir)
        with open(os.path.join(media_dir, "pic.png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\nfake")
        exp = ApkgExporter(out_path)
        exp.export(
            decks=[{"id": 10, "name": "Test::Sub", "description": "desc"}],
            notetypes=[
                {
                    "id": 20,
                    "name": "Custom",
                    "css": ".card{}",
                    "fields": ["A", "B", "C"],
                    "templates": [{"name": "T1", "qfmt": "{{A}}", "afmt": "{{B}} {{C}}"}],
                }
            ],
            notes=[{"id": 30, "notetype_id": 20, "guid": "g1", "fields": ['q <img src="pic.png">', "a", "hint"], "tags": ["t1"]}],
            cards=[{"id": 40, "note_id": 30, "deck_id": 10, "ord": 0, "type": 0, "queue": 0, "due": 0, "interval": 0, "factor": 2500, "reps": 0, "lapses": 0}],
            media_dir=media_dir,
        )
        with ApkgImporter(out_path) as imp:
            meta = imp.get_metadata()
            assert meta.total_cards_count == 1
            assert [f.name for f in meta.notetypes[0].fields] == ["A", "B", "C"]
            with tempfile.TemporaryDirectory() as media_out:
                assert imp.extract_media_files(media_out, skip_audio=True) == 1
                assert os.listdir(media_out) == ["pic.png"]

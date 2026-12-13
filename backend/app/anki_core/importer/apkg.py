"""
Anki Package (.apkg / .colpkg) Importer.
Safely extracts and parses decks, notetypes, notes, cards, and media.
Supports both legacy Anki databases (collection.anki2 / collection.anki21)
and modern Anki v18+ zstd-compressed SQLite + Protobuf packages (collection.anki21b).
"""

import io
import os
import zipfile
import sqlite3
import json
import tempfile
import shutil
from typing import Dict, Any, Generator, List, Tuple, Optional
from pydantic import BaseModel

try:
    import zstandard as zstd
except ImportError:
    zstd = None

_ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
_AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac", ".opus", ".wma"}


def _zstd_decompress_bytes(data: bytes) -> bytes:
    """Decompress zstd payload safely even when frame content size is omitted."""
    if not data.startswith(_ZSTD_MAGIC):
        return data
    if zstd is None:
        raise RuntimeError("zstandard is required to import Anki 2.1b (.apkg) packages.")
    out = io.BytesIO()
    zstd.ZstdDecompressor().copy_stream(io.BytesIO(data), out)
    return out.getvalue()


def _parse_protobuf_wire(buf: bytes) -> List[Tuple[int, str, Any]]:
    """Minimal, dependency-free Protobuf wire parser (varint / length-delimited / fixed)."""
    pos = 0
    length = len(buf)
    fields: List[Tuple[int, str, Any]] = []
    while pos < length:
        key = 0
        shift = 0
        while pos < length:
            b = buf[pos]
            pos += 1
            key |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        fno, wire = key >> 3, key & 7
        if wire == 0:
            val = 0
            shift = 0
            while pos < length:
                b = buf[pos]
                pos += 1
                val |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            fields.append((fno, "varint", val))
        elif wire == 1:
            pos += 8
        elif wire == 2:
            ln = 0
            shift = 0
            while pos < length:
                b = buf[pos]
                pos += 1
                ln |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            val_bytes = buf[pos : pos + ln]
            pos += ln
            fields.append((fno, "bytes", val_bytes))
        elif wire == 5:
            pos += 4
        else:
            break
    return fields


def _unicase_collate(a: Optional[str], b: Optional[str]) -> int:
    la = (a or "").lower()
    lb = (b or "").lower()
    return (la > lb) - (la < lb)


class ImportedDeck(BaseModel):
    id: int
    name: str
    description: Optional[str] = ""


class ImportedField(BaseModel):
    name: str
    ord: int


class ImportedTemplate(BaseModel):
    name: str
    ord: int
    qfmt: str
    afmt: str


class ImportedNotetype(BaseModel):
    id: int
    name: str
    css: str
    fields: List[ImportedField]
    templates: List[ImportedTemplate]


class ImportedNote(BaseModel):
    id: int
    guid: str
    notetype_id: int
    fields: List[str]
    tags: List[str]


class ImportedCard(BaseModel):
    id: int
    note_id: int
    deck_id: int
    ord: int
    type: int
    queue: int
    due: int
    interval: int
    factor: int
    reps: int
    lapses: int


class ApkgPackageData(BaseModel):
    decks: List[ImportedDeck]
    notetypes: List[ImportedNotetype]
    total_notes_count: int
    total_cards_count: int


class ApkgImporter:
    """Safe, high-speed extractor for Anki .apkg packages (legacy & v18+ .anki21b)."""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self._temp_dir: Optional[str] = None
        self._db_path: Optional[str] = None
        self._media_map: Dict[str, str] = {}

    def __enter__(self):
        self._extract()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()

    def cleanup(self):
        """Remove temporary directory."""
        if self._temp_dir and os.path.exists(self._temp_dir):
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None

    def _connect_sqlite(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.create_collation("unicase", _unicase_collate)
        return conn

    def _extract(self):
        """Safely extract ZIP and find Anki database file."""
        if not zipfile.is_zipfile(self.file_path):
            raise ValueError(f"File {self.file_path} is not a valid zip archive.")

        self._temp_dir = tempfile.mkdtemp(prefix="anki_import_")

        with zipfile.ZipFile(self.file_path, "r") as z:
            real_temp_dir = os.path.realpath(self._temp_dir)

            # 1. Zip-slip protection check
            for member in z.namelist():
                member_path = os.path.realpath(os.path.join(self._temp_dir, member))
                if not member_path.startswith(real_temp_dir):
                    raise ValueError(f"Security error: Zip path traversal detected ({member})")

            # 2. Extract database candidates (prefer anki21b -> anki21 -> anki2)
            target_db = None
            if "collection.anki21b" in z.namelist() and zstd is not None:
                z.extract("collection.anki21b", self._temp_dir)
                comp_path = os.path.join(self._temp_dir, "collection.anki21b")
                decomp_path = os.path.join(self._temp_dir, "collection.anki21")
                dctx = zstd.ZstdDecompressor()
                with open(comp_path, "rb") as ifh, open(decomp_path, "wb") as ofh:
                    dctx.copy_stream(ifh, ofh)
                target_db = decomp_path
            elif "collection.anki21" in z.namelist():
                z.extract("collection.anki21", self._temp_dir)
                target_db = os.path.join(self._temp_dir, "collection.anki21")
            elif "collection.anki2" in z.namelist():
                z.extract("collection.anki2", self._temp_dir)
                target_db = os.path.join(self._temp_dir, "collection.anki2")
            else:
                raise ValueError("No collection database found in Anki package.")

            self._db_path = target_db

            # 3. Extract media mapping (JSON in legacy; zstd Protobuf MediaEntries in anki21b)
            if "media" in z.namelist():
                try:
                    raw_media = z.read("media")
                    if raw_media.startswith(_ZSTD_MAGIC):
                        dec_media = _zstd_decompress_bytes(raw_media)
                        media_map: Dict[str, str] = {}
                        idx = 0
                        for fno, wtype, val in _parse_protobuf_wire(dec_media):
                            if fno == 1 and wtype == "bytes":
                                fname = ""
                                for sub_no, sub_wtype, sub_val in _parse_protobuf_wire(val):
                                    if sub_no == 1 and sub_wtype == "bytes":
                                        fname = sub_val.decode("utf-8", errors="replace")
                                        break
                                if fname:
                                    media_map[str(idx)] = fname
                                idx += 1
                        self._media_map = media_map
                    else:
                        self._media_map = json.loads(raw_media.decode("utf-8", errors="replace"))
                except Exception:
                    self._media_map = {}

    def extract_media_files(self, target_media_dir: str, skip_audio: bool = True) -> int:
        """Extract non-audio media files (images, etc.) from .apkg to destination folder."""
        if not self._media_map or not self._temp_dir:
            return 0

        os.makedirs(target_media_dir, exist_ok=True)
        count = 0

        with zipfile.ZipFile(self.file_path, "r") as z:
            names_set = set(z.namelist())
            for zip_num_str, real_filename in self._media_map.items():
                if zip_num_str not in names_set:
                    continue
                safe_filename = os.path.basename(real_filename)
                if not safe_filename:
                    continue
                ext = os.path.splitext(safe_filename)[1].lower()
                if skip_audio and ext in _AUDIO_EXTENSIONS:
                    continue
                out_path = os.path.join(target_media_dir, safe_filename)
                raw_bytes = z.read(zip_num_str)
                if raw_bytes.startswith(_ZSTD_MAGIC):
                    raw_bytes = _zstd_decompress_bytes(raw_bytes)
                with open(out_path, "wb") as dst:
                    dst.write(raw_bytes)
                count += 1
        return count

    def get_metadata(self) -> ApkgPackageData:
        """Parse Decks and Notetypes for both legacy (col JSON) and modern v18+ (normalized tables)."""
        conn = self._connect_sqlite()
        try:
            cur = conn.cursor()
            tables = {
                r[0]
                for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }

            cur.execute("SELECT models, decks FROM col LIMIT 1")
            row = cur.fetchone()
            if not row:
                raise ValueError("Invalid Anki collection: 'col' table is empty.")

            models_raw = (row[0] or "").strip()
            decks_raw = (row[1] or "").strip()

            decks: List[ImportedDeck] = []
            notetypes: List[ImportedNotetype] = []

            if models_raw and decks_raw:
                # --- Legacy Anki schema (anki2 / anki21) ---
                models_json = json.loads(models_raw)
                decks_json = json.loads(decks_raw)

                for did_str, d in decks_json.items():
                    did = int(did_str)
                    name = (d.get("name") or "Default").replace("\x1f", "::")
                    desc = d.get("desc", "")
                    decks.append(ImportedDeck(id=did, name=name, description=desc))

                for mid_str, m in models_json.items():
                    mid = int(mid_str)
                    name = m.get("name", "Basic")
                    css = m.get("css", "")
                    fields = [
                        ImportedField(name=f.get("name", ""), ord=f.get("ord", 0))
                        for f in m.get("flds", [])
                    ]
                    templates = [
                        ImportedTemplate(
                            name=tmpl.get("name", ""),
                            ord=tmpl.get("ord", 0),
                            qfmt=tmpl.get("qfmt", ""),
                            afmt=tmpl.get("afmt", ""),
                        )
                        for tmpl in m.get("tmpls", [])
                    ]
                    notetypes.append(
                        ImportedNotetype(
                            id=mid,
                            name=name,
                            css=css,
                            fields=fields,
                            templates=templates,
                        )
                    )
            elif {"decks", "notetypes", "fields", "templates"}.issubset(tables):
                # --- Modern Anki schema v18+ (collection.anki21b) ---
                for did, dname in cur.execute("SELECT id, name FROM decks").fetchall():
                    clean_name = (dname or "Default").replace("\x1f", "::")
                    decks.append(ImportedDeck(id=int(did), name=clean_name, description=""))

                # Only import notetypes actually referenced by notes (or all if notes is empty)
                used_mids = {
                    int(r[0]) for r in cur.execute("SELECT DISTINCT mid FROM notes").fetchall()
                }
                nt_rows = cur.execute("SELECT id, name, config FROM notetypes").fetchall()
                for mid, mname, cfg_blob in nt_rows:
                    mid_int = int(mid)
                    if used_mids and mid_int not in used_mids:
                        continue
                    css = ""
                    if isinstance(cfg_blob, (bytes, bytearray)):
                        for fno, wtype, val in _parse_protobuf_wire(bytes(cfg_blob)):
                            if fno == 3 and wtype == "bytes":
                                css = val.decode("utf-8", errors="replace")
                                break

                    fld_rows = cur.execute(
                        "SELECT name, ord FROM fields WHERE ntid = ? ORDER BY ord ASC", (mid_int,)
                    ).fetchall()
                    fields = [ImportedField(name=fn, ord=int(ford)) for fn, ford in fld_rows]

                    tmpl_rows = cur.execute(
                        "SELECT name, ord, config FROM templates WHERE ntid = ? ORDER BY ord ASC",
                        (mid_int,),
                    ).fetchall()
                    templates: List[ImportedTemplate] = []
                    for tname, tord, tcfg in tmpl_rows:
                        qfmt = ""
                        afmt = ""
                        if isinstance(tcfg, (bytes, bytearray)):
                            for fno, wtype, val in _parse_protobuf_wire(bytes(tcfg)):
                                if fno == 1 and wtype == "bytes":
                                    qfmt = val.decode("utf-8", errors="replace")
                                elif fno == 2 and wtype == "bytes":
                                    afmt = val.decode("utf-8", errors="replace")
                        templates.append(
                            ImportedTemplate(
                                name=tname or f"Card {int(tord) + 1}",
                                ord=int(tord),
                                qfmt=qfmt,
                                afmt=afmt,
                            )
                        )

                    notetypes.append(
                        ImportedNotetype(
                            id=mid_int,
                            name=mname or "Basic",
                            css=css,
                            fields=fields,
                            templates=templates,
                        )
                    )
            else:
                raise ValueError("Unsupported Anki collection schema.")

            cur.execute("SELECT count(*) FROM notes")
            notes_count = cur.fetchone()[0]

            cur.execute("SELECT count(*) FROM cards")
            cards_count = cur.fetchone()[0]

            return ApkgPackageData(
                decks=decks,
                notetypes=notetypes,
                total_notes_count=notes_count,
                total_cards_count=cards_count,
            )
        finally:
            conn.close()

    def iter_notes(self, batch_size: int = 5000) -> Generator[List[ImportedNote], None, None]:
        """Stream notes in batches."""
        conn = self._connect_sqlite()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id, guid, mid, flds, tags FROM notes")

            while True:
                rows = cur.fetchmany(batch_size)
                if not rows:
                    break
                batch = []
                for r in rows:
                    nid = r[0]
                    guid = r[1]
                    mid = r[2]
                    fields_list = r[3].split("\x1f") if r[3] else []
                    tags_str = r[4].strip() if r[4] else ""
                    tags_list = [t for t in tags_str.split(" ") if t] if tags_str else []
                    batch.append(
                        ImportedNote(
                            id=nid,
                            guid=guid,
                            notetype_id=mid,
                            fields=fields_list,
                            tags=tags_list,
                        )
                    )
                yield batch
        finally:
            conn.close()

    def iter_cards(self, batch_size: int = 5000) -> Generator[List[ImportedCard], None, None]:
        """Stream cards in batches."""
        conn = self._connect_sqlite()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, nid, did, ord, type, queue, due, ivl, factor, reps, lapses FROM cards"
            )

            while True:
                rows = cur.fetchmany(batch_size)
                if not rows:
                    break
                batch = []
                for r in rows:
                    batch.append(
                        ImportedCard(
                            id=r[0],
                            note_id=r[1],
                            deck_id=r[2],
                            ord=r[3],
                            type=r[4],
                            queue=r[5],
                            due=r[6],
                            interval=r[7],
                            factor=r[8],
                            reps=r[9],
                            lapses=r[10],
                        )
                    )
                yield batch
        finally:
            conn.close()

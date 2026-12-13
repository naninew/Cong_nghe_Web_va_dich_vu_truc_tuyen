"""
Cards and Browser API Endpoints.
Provides card browsing, Unicode-safe search across arbitrary note fields & tags,
weak/lapsed card filtering, dynamic field schemas, note editing, and SRS reset.
"""

import html as html_lib
import json
import re
from typing import List, Optional, Dict
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func, or_, and_, cast, Text

from ...db.session import get_db
from ...models.user import User
from ...models.deck import Deck
from ...models.card import Card, Note
from ...models.notetype import Notetype
from ...core.deps import get_current_user
from ...services.deck_service import DeckService
from ...services.study_service import StudyService
from ...anki_core.template.renderer import TemplateRenderer
from ...anki_core.search.query import SearchQueryParser

router = APIRouter(prefix="/cards", tags=["cards"])

_SOUND_RE = re.compile(r"\[sound:[^\]]*\]", re.IGNORECASE)
_SCRIPT_STYLE_RE = re.compile(r"<(script|style).*?>.*?</\1>", re.DOTALL | re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean_preview(raw: str, max_len: int = 180) -> str:
    if not raw:
        return ""
    text = _SOUND_RE.sub("", raw)
    text = _SCRIPT_STYLE_RE.sub(" ", text)
    if "<img" in text.lower() and not _TAG_RE.sub("", text).strip():
        return "[Hình ảnh]"
    text = re.sub(r"<(br|p|div|li)[^>]*>", " ", text, flags=re.IGNORECASE)
    text = _TAG_RE.sub(" ", text)
    text = html_lib.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        return text[: max_len - 1].rstrip() + "…"
    return text


class CardBrowseItem(BaseModel):
    id: int
    deck_id: int
    deck_name: str
    note_id: int
    notetype_name: str
    ord: int
    type: int
    queue: int
    state_key: str
    state_label: str
    due: int
    ivl: int
    factor: int
    reps: int
    lapses: int
    field_order: List[str]
    fields: Dict[str, str]
    field_previews: Dict[str, str]
    tags: List[str]


class CardBrowseResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    common_fields: List[str]
    items: List[CardBrowseItem]


class CardUpdateRequest(BaseModel):
    fields: Optional[Dict[str, str]] = None
    tags: Optional[List[str]] = None
    is_suspended: Optional[bool] = None


class CardCreateRequest(BaseModel):
    deck_id: int
    notetype_id: int
    fields: Dict[str, str]
    tags: Optional[List[str]] = []


def _escape_like(val: str) -> str:
    """Escape SQL LIKE wildcards using '!' so backslashes remain literal in Postgres and SQLite."""
    return val.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def _text_match_condition(term: str):
    """
    Build a dialect-independent text match condition on Note.fields and Note.tags.
    Also matches \\uXXXX JSON-escaped forms in case rows were serialized ASCII-escaped.
    Uses ESCAPE '!' so literal backslashes in \\uXXXX match identically in PostgreSQL and SQLite.
    """
    safe_term = _escape_like(term)
    pattern = f"%{safe_term}%"
    conds = [
        cast(Note.fields, Text).ilike(pattern, escape="!"),
        cast(Note.tags, Text).ilike(pattern, escape="!"),
    ]
    ascii_escaped = json.dumps(term, ensure_ascii=True)[1:-1]
    if ascii_escaped and ascii_escaped != term:
        safe_ascii = _escape_like(ascii_escaped)
        conds.append(cast(Note.fields, Text).ilike(f"%{safe_ascii}%", escape="!"))
        conds.append(cast(Note.tags, Text).ilike(f"%{safe_ascii}%", escape="!"))
    return or_(*conds)


@router.get("/browse", response_model=CardBrowseResponse)
async def browse_cards(
    deck_id: Optional[int] = Query(None),
    state: str = Query("all", pattern="^(all|lapsed|due|learning|new|suspended)$"),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Search and filter user cards with pagination.
    Supports filtering by deck (including all subdecks), card state, and keyword/Anki-query search.
    Returns dynamic field schemas so every deck format renders accurately.
    """
    now_ts, today_days, _ = StudyService.get_day_timing()

    conditions = [Card.user_id == user.id]

    if deck_id:
        child_ids = await DeckService.get_deck_and_child_ids(db, user.id, deck_id)
        conditions.append(Card.deck_id.in_(child_ids))

    if state == "lapsed":
        conditions.append(StudyService.weak_cards_condition(user.id))
    elif state == "due":
        conditions.append(
            or_(
                and_(Card.queue == 1, Card.due <= now_ts),
                and_(Card.queue == 3, Card.due <= today_days),
                and_(Card.queue == 2, Card.due <= today_days),
            )
        )
    elif state == "learning":
        conditions.append(Card.queue.in_([1, 3]))
    elif state == "new":
        conditions.append(Card.queue == 0)
    elif state == "suspended":
        conditions.append(Card.queue == -1)

    note_join_needed = False
    deck_join_needed = False
    if search and search.strip():
        parsed = SearchQueryParser.parse(search.strip())
        if parsed.is_due:
            conditions.append(
                or_(
                    and_(Card.queue == 1, Card.due <= now_ts),
                    and_(Card.queue == 3, Card.due <= today_days),
                    and_(Card.queue == 2, Card.due <= today_days),
                )
            )
        if parsed.is_new:
            conditions.append(Card.queue == 0)
        if parsed.is_learn:
            conditions.append(Card.queue.in_([1, 3]))
        if parsed.is_review:
            conditions.append(Card.queue == 2)
        if parsed.is_suspended is True:
            conditions.append(Card.queue == -1)
        elif parsed.is_suspended is False:
            conditions.append(Card.queue != -1)
        if parsed.flag is not None:
            conditions.append(Card.flags == parsed.flag)

        for dname in parsed.deck_names:
            deck_join_needed = True
            conditions.append(Deck.name.ilike(f"%{dname}%"))

        for tag in parsed.tags:
            note_join_needed = True
            conditions.append(cast(Note.tags, Text).ilike(f"%{tag}%"))

        for term in parsed.text_terms:
            note_join_needed = True
            conditions.append(_text_match_condition(term))

    count_stmt = select(func.count(Card.id))
    if note_join_needed:
        count_stmt = count_stmt.join(Card.note)
    if deck_join_needed:
        count_stmt = count_stmt.join(Card.deck)
    count_stmt = count_stmt.where(and_(*conditions))
    total = (await db.execute(count_stmt)).scalar() or 0

    stmt = select(Card).options(
        selectinload(Card.deck),
        selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
    )
    if note_join_needed:
        stmt = stmt.join(Card.note)
    if deck_join_needed:
        stmt = stmt.join(Card.deck)
    stmt = stmt.where(and_(*conditions))

    if state == "lapsed":
        stmt = stmt.order_by(Card.lapses.desc(), Card.id)
    else:
        stmt = stmt.order_by(Card.id)

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    cards = (await db.execute(stmt)).scalars().all()

    items: List[CardBrowseItem] = []
    seen_field_signatures: List[tuple] = []

    for c in cards:
        note = c.note
        notetype = note.notetype if note else None

        fields_dict: Dict[str, str] = {}
        previews_dict: Dict[str, str] = {}
        field_order: List[str] = []

        if notetype and notetype.fields:
            ordered_f = sorted(notetype.fields, key=lambda f: f.ord)
            for idx, fld in enumerate(ordered_f):
                val = note.fields[idx] if note and idx < len(note.fields) else ""
                field_order.append(fld.name)
                fields_dict[fld.name] = val
                previews_dict[fld.name] = _clean_preview(val)
        elif note and note.fields:
            for idx, val in enumerate(note.fields):
                fname = f"Trường {idx + 1}"
                field_order.append(fname)
                fields_dict[fname] = val
                previews_dict[fname] = _clean_preview(val)

        if field_order:
            seen_field_signatures.append(tuple(field_order))

        if c.queue == -1:
            state_key, state_lbl = "suspended", "Tạm dừng"
        elif c.queue == 0:
            state_key, state_lbl = "new", "Mới"
        elif c.queue in (1, 3):
            state_key, state_lbl = "learning", "Đang học"
        elif c.queue == 2:
            if c.due <= today_days:
                state_key, state_lbl = "due", "Đến hạn"
            else:
                state_key, state_lbl = "review", "Ôn tập"
        else:
            state_key, state_lbl = "buried", "Ẩn tạm"

        items.append(
            CardBrowseItem(
                id=c.id,
                deck_id=c.deck_id,
                deck_name=c.deck.name if c.deck else "Mặc định",
                note_id=c.note_id,
                notetype_name=notetype.name if notetype else "Cơ bản",
                ord=c.ord,
                type=c.type,
                queue=c.queue,
                state_key=state_key,
                state_label=state_lbl,
                due=c.due,
                ivl=c.ivl,
                factor=c.factor,
                reps=c.reps,
                lapses=c.lapses,
                field_order=field_order,
                fields=fields_dict,
                field_previews=previews_dict,
                tags=note.tags if note and note.tags else [],
            )
        )

    common_fields: List[str] = []
    if seen_field_signatures and len(set(seen_field_signatures)) == 1:
        common_fields = list(seen_field_signatures[0])

    total_pages = max(1, (total + page_size - 1) // page_size) if page_size > 0 else 1
    return CardBrowseResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        common_fields=common_fields,
        items=items,
    )


@router.get("/{card_id}")
async def get_card_detail(
    card_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve complete card details, rendered HTML preview, and review logs."""
    stmt = (
        select(Card)
        .options(
            selectinload(Card.deck),
            selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
            selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.templates),
            selectinload(Card.revlogs),
        )
        .where(Card.id == card_id, Card.user_id == user.id)
    )
    res = await db.execute(stmt)
    card = res.scalars().first()
    if not card:
        raise HTTPException(status_code=404, detail="Không tìm thấy thẻ.")

    note = card.note
    notetype = note.notetype

    fields_dict: Dict[str, str] = {}
    ordered_f = sorted(notetype.fields, key=lambda f: f.ord) if notetype else []
    for idx, fld in enumerate(ordered_f):
        val = note.fields[idx] if idx < len(note.fields) else ""
        fields_dict[fld.name] = val

    template = (
        notetype.templates[card.ord]
        if notetype and card.ord < len(notetype.templates)
        else (notetype.templates[0] if notetype and notetype.templates else None)
    )
    renderer = TemplateRenderer(media_base_url=f"/media/{user.id}")
    rendered = renderer.render_card(
        qfmt=template.qfmt if template else "{{Front}}",
        afmt=template.afmt if template else "{{Back}}",
        fields=fields_dict,
        css=notetype.css if notetype else "",
        card_ord=card.ord,
    )

    recent_logs = [
        {
            "id": log.id,
            "rating": log.rating,
            "new_ivl": log.new_ivl,
            "last_ivl": log.last_ivl,
            "review_type": log.review_type,
            "time_taken_ms": log.time_taken_ms,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in sorted(card.revlogs, key=lambda l: l.id, reverse=True)[:10]
    ]

    return {
        "id": card.id,
        "deck_id": card.deck_id,
        "deck_name": card.deck.name if card.deck else "Mặc định",
        "notetype_name": notetype.name if notetype else "Cơ bản",
        "note_id": card.note_id,
        "ord": card.ord,
        "type": card.type,
        "queue": card.queue,
        "due": card.due,
        "ivl": card.ivl,
        "factor": card.factor,
        "reps": card.reps,
        "lapses": card.lapses,
        "fields": fields_dict,
        "tags": note.tags if note and note.tags else [],
        "rendered": rendered,
        "revlogs": recent_logs,
    }


@router.patch("/{card_id}")
async def update_card(
    card_id: int,
    req: CardUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Edit note fields, tags, or suspend/unsuspend card."""
    stmt = (
        select(Card)
        .options(
            selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
        )
        .where(Card.id == card_id, Card.user_id == user.id)
    )
    res = await db.execute(stmt)
    card = res.scalars().first()
    if not card:
        raise HTTPException(status_code=404, detail="Không tìm thấy thẻ.")

    note = card.note
    if req.fields and note:
        ordered_f = sorted(note.notetype.fields, key=lambda f: f.ord)
        current_fields = list(note.fields)
        while len(current_fields) < len(ordered_f):
            current_fields.append("")
        for idx, fld in enumerate(ordered_f):
            if fld.name in req.fields:
                current_fields[idx] = req.fields[fld.name]
        note.fields = current_fields

    if req.tags is not None and note:
        note.tags = req.tags

    if req.is_suspended is not None:
        if req.is_suspended:
            card.queue = -1
        else:
            card.queue = 0 if card.type == 0 else (2 if card.type == 2 else 1)

    await db.commit()
    return {"success": True, "message": "Cập nhật thẻ thành công."}


@router.post("/{card_id}/reset")
async def reset_card_progress(
    card_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Reset card SRS memory state back to a brand new card."""
    stmt = select(Card).where(Card.id == card_id, Card.user_id == user.id)
    res = await db.execute(stmt)
    card = res.scalars().first()
    if not card:
        raise HTTPException(status_code=404, detail="Không tìm thấy thẻ.")

    card.type = 0
    card.queue = 0
    card.due = 0
    card.ivl = 0
    card.factor = 2500
    card.reps = 0
    card.lapses = 0
    card.left = 0
    card.fsrs_stability = None
    card.fsrs_difficulty = None

    await db.commit()
    return {"success": True, "message": "Đã đặt lại tiến độ thẻ về Mới."}


@router.get("/notetypes/list")
async def list_notetypes(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve available notetypes and their field definitions for the current user."""
    stmt = (
        select(Notetype)
        .options(
            selectinload(Notetype.fields),
            selectinload(Notetype.templates),
        )
        .where(Notetype.user_id == user.id)
    )
    res = await db.execute(stmt)
    notetypes = res.scalars().all()

    return [
        {
            "id": nt.id,
            "name": nt.name,
            "fields": [
                {"id": f.id, "name": f.name, "ord": f.ord}
                for f in sorted(nt.fields, key=lambda f: f.ord)
            ],
            "templates": [
                {"id": t.id, "name": t.name, "ord": t.ord}
                for t in sorted(nt.templates, key=lambda t: t.ord)
            ],
        }
        for nt in notetypes
    ]


@router.post("")
async def create_card_and_note(
    req: CardCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new note with cards across all its templates in the specified deck."""
    d_stmt = select(Deck).where(Deck.id == req.deck_id, Deck.user_id == user.id)
    deck = (await db.execute(d_stmt)).scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ thẻ.")

    nt_stmt = (
        select(Notetype)
        .options(
            selectinload(Notetype.fields),
            selectinload(Notetype.templates),
        )
        .where(Notetype.id == req.notetype_id, Notetype.user_id == user.id)
    )
    notetype = (await db.execute(nt_stmt)).scalars().first()
    if notetype is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy loại thẻ.")

    ordered_f = sorted(notetype.fields, key=lambda f: f.ord)
    note_fields_arr = [req.fields.get(f.name, "") for f in ordered_f]

    note_id = int(str(uuid.uuid4().int)[:13])
    note = Note(
        id=note_id,
        user_id=user.id,
        notetype_id=notetype.id,
        guid=str(uuid.uuid4()),
        fields=note_fields_arr,
        tags=req.tags or [],
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(note)

    created_cards = []
    for tmpl in notetype.templates:
        card_id = int(str(uuid.uuid4().int)[:13])
        card = Card(
            id=card_id,
            user_id=user.id,
            note_id=note.id,
            deck_id=deck.id,
            ord=tmpl.ord,
            type=0,
            queue=0,
            due=0,
            ivl=0,
            factor=2500,
            reps=0,
            lapses=0,
            left=0,
        )
        db.add(card)
        created_cards.append(card_id)

    await db.commit()
    return {
        "success": True,
        "note_id": note_id,
        "created_cards": created_cards,
        "message": f"Đã tạo ghi chú mới với {len(created_cards)} thẻ.",
    }


@router.delete("/{card_id}")
async def delete_card(
    card_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a card and delete the parent note if no other cards remain."""
    stmt = (
        select(Card)
        .options(selectinload(Card.note).selectinload(Note.cards))
        .where(Card.id == card_id, Card.user_id == user.id)
    )
    card = (await db.execute(stmt)).scalars().first()
    if not card:
        raise HTTPException(status_code=404, detail="Không tìm thấy thẻ.")

    parent_note = card.note
    await db.delete(card)

    if parent_note and len(parent_note.cards) <= 1:
        await db.delete(parent_note)

    await db.commit()
    return {"success": True, "message": "Đã xóa thẻ thành công."}

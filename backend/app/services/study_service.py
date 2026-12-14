"""
Study Session and Card Review Service.
Retrieves queued cards, renders templates (including dynamic MCQ & standard cards),
persists daily deck bonuses/study time in DB, and applies FSRS-5 / SM-2 scheduling.
Implements Anki-compliant Day Rollover (4:00 AM UTC+7) and Daily Limits.
"""

import os
import re
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone, date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import or_, and_, func

from ..core.config import settings
from ..models.user import User
from ..models.deck import Deck, DeckConfig, DailyDeckProgress
from ..models.card import Card, Note, Revlog
from ..models.notetype import Notetype
from ..schemas.study import (
    CardDetailResponse,
    CardRenderedView,
    CleanCardView,
    QuizOption,
    StudyQueueResponse,
    CardAnswerResponse,
)
from ..anki_core import (
    CardState,
    DeckConfigParams,
    Rating,
    ReviewType,
    get_scheduler,
    TemplateRenderer,
)
from .deck_service import DeckService
from .kn.study_order import KnowledgeStudyOrder

# Anki "learn ahead limit": when nothing else is due, learning cards due within this window are shown.
LEARN_AHEAD_SECS = 20 * 60


def _clean_html_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\[sound:[^\]]*\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<(script|style).*?>.*?</\1>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<(br|p|div|li)[^>]*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = (
        text.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "\n".join(lines)


def _extract_image_url(fields: List[str], user_id: str, media_dir: str) -> Optional[str]:
    all_fields_str = " ".join(fields)
    img_matches = re.findall(r'<img[^>]+src=["\'](.*?)["\']', all_fields_str, flags=re.IGNORECASE)
    for img_filename in img_matches:
        img_basename = os.path.basename(img_filename.strip())
        if not img_basename:
            continue
        user_img = os.path.join(media_dir, user_id, img_basename)
        global_img = os.path.join(media_dir, img_basename)
        if os.path.isfile(user_img):
            return f"/media/{user_id}/{img_basename}"
        if os.path.isfile(global_img):
            return f"/media/{img_basename}"
    return None


def _extract_field_image_url(field_html: str, user_id: str, media_dir: str) -> Optional[str]:
    """Resolve the first <img src> of one field to a /media URL (only if the file exists)."""
    if not field_html:
        return None
    return _extract_image_url([field_html], user_id, media_dir)


def _detect_mcq_fields(
    field_map: Dict[str, str],
    user_id: Optional[str] = None,
    media_dir: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Detect MCQ card schemas dynamically:
    - (AnkiVN) GPLX B2: id, answer, question, a, b, c, d, notes
    - (Anki 2.1b) GPLX A/A1: Câu, Câu hỏi, Hình ảnh, Đáp án A..D, Đáp án đúng, Chương
    - Generic MCQ: Question + OptionA..D + Answer

    When ``user_id`` and ``media_dir`` are given, each option also carries the
    image referenced inside its own field (if any).
    """
    def _option_image(raw_html: str) -> Optional[str]:
        if not user_id or not media_dir:
            return None
        return _extract_field_image_url(raw_html, user_id, media_dir)

    q_text = ""
    for key in ("question", "câu hỏi", "cau hoi", "prompt"):
        if field_map.get(key):
            q_text = _clean_html_text(field_map[key])
            break
    if not q_text:
        return None

    opt_keys_sets = [
        ("A", ["a", "đáp án a", "dap an a", "option a", "option_a"]),
        ("B", ["b", "đáp án b", "dap an b", "option b", "option_b"]),
        ("C", ["c", "đáp án c", "dap an c", "option c", "option_c"]),
        ("D", ["d", "đáp án d", "dap an d", "option d", "option_d"]),
    ]
    options: List[QuizOption] = []
    for letter, aliases in opt_keys_sets:
        for alias in aliases:
            if field_map.get(alias):
                raw_opt = field_map[alias]
                cleaned = _clean_html_text(raw_opt)
                opt_img = _option_image(raw_opt)
                if cleaned or opt_img:
                    # Strip redundant "1. " or "A. " prefix only if needed? Keep clean readable label
                    options.append(QuizOption(key=letter, label=cleaned, image_url=opt_img))
                break

    if len(options) < 2:
        return None

    ans_raw = ""
    for key in ("answer", "đáp án đúng", "dap an dung", "correct", "correct_answer"):
        if field_map.get(key):
            ans_raw = _clean_html_text(field_map[key]).strip()
            break

    correct_key = "A"
    if ans_raw:
        m = re.search(r"\b([A-Da-d1-4])\b", ans_raw)
        if m:
            tok = m.group(1).upper()
            num_map = {"1": "A", "2": "B", "3": "C", "4": "D"}
            correct_key = num_map.get(tok, tok)
        else:
            # Match by option label content
            for opt in options:
                if ans_raw.lower() in opt.label.lower() or opt.label.lower() in ans_raw.lower():
                    correct_key = opt.key
                    break

    explanation = ""
    for key in ("notes", "explanation", "giải thích", "giai thich", "chương", "chuong"):
        if field_map.get(key):
            explanation = _clean_html_text(field_map[key])
            break

    title_prefix = ""
    for key in ("câu", "id"):
        if field_map.get(key):
            title_prefix = _clean_html_text(field_map[key])
            break

    return {
        "title_prefix": title_prefix,
        "question": q_text,
        "options": options,
        "correct_key": correct_key,
        "explanation": explanation,
    }


class StudyService:

    @staticmethod
    def get_day_timing(now_ts: Optional[int] = None) -> tuple[int, int, datetime]:
        """
        Calculates Anki 4:00 AM Day Rollover (UTC+7).
        Returns (current_timestamp, day_num, day_start_datetime_utc).
        """
        if now_ts is None:
            now_ts = int(datetime.now(timezone.utc).timestamp())
        tz_offset = 7 * 3600  # UTC+7
        local_now_ts = now_ts + tz_offset
        rollover_offset = 4 * 3600  # 4:00 AM
        day_num = (local_now_ts - rollover_offset) // 86400
        today_start_local_ts = day_num * 86400 + rollover_offset
        today_start_utc_ts = today_start_local_ts - tz_offset
        day_start_dt = datetime.utcfromtimestamp(today_start_utc_ts)
        return now_ts, day_num, day_start_dt

    @staticmethod
    def weak_cards_condition(user_id: str):
        """
        Cards considered weak and eligible for Review Weak Cards:
        - lapses > 0, OR
        - flagged (flags > 0), OR
        - low ease factor (< 2100 on review cards), OR
        - ever rated Again (1) in Revlog (including Learning or Quiz mistakes).
        """
        again_card_ids = select(Revlog.card_id).where(
            Revlog.user_id == user_id,
            Revlog.rating == 1,
        )
        return or_(
            Card.lapses > 0,
            Card.flags > 0,
            and_(Card.queue == 2, Card.factor < 2100),
            Card.id.in_(again_card_ids),
        )

    @staticmethod
    def extract_clean_card_data(
        card: Card,
        note: Note,
        user_id: str,
        media_dir: str,
    ) -> CleanCardView:
        """
        Extracts clean, structured text data dynamically for any card schema
        (MCQ, Vocabulary, Kanji, Grammar, Basic Front/Back, arbitrary multi-field).
        Audio is stripped system-wide (audio_url is always None).
        """
        fields = note.fields or []
        notetype = note.notetype
        ordered_field_defs = (
            sorted(notetype.fields, key=lambda x: x.ord)
            if notetype and notetype.fields
            else []
        )
        field_names = [f.name for f in ordered_field_defs]
        field_map: Dict[str, str] = {}
        extra_fields: List[Dict[str, str]] = []
        for idx, name in enumerate(field_names):
            raw_val = fields[idx] if idx < len(fields) else ""
            field_map[name.lower()] = raw_val
            cleaned_val = _clean_html_text(raw_val)
            if cleaned_val:
                extra_fields.append({"name": name, "value": cleaned_val})

        image_url = _extract_image_url(fields, user_id, media_dir)

        # Check MCQ schema first (e.g. GPLX B2, GPLX A1)
        mcq = _detect_mcq_fields(field_map, user_id, media_dir)
        if mcq:
            correct_opt = next(
                (o for o in mcq["options"] if o.key == mcq["correct_key"]),
                mcq["options"][0],
            )
            return CleanCardView(
                term=mcq["question"],
                phonetic=mcq["title_prefix"],
                meaning=f"Đáp án {mcq['correct_key']}: {correct_opt.label}",
                examples=[mcq["explanation"]] if mcq["explanation"] else [],
                audio_url=None,
                image_url=image_url,
                level_tag=mcq["title_prefix"] or "Trắc nghiệm",
                notes=mcq["explanation"],
                card_format="mcq",
                mcq_options=mcq["options"],
                mcq_correct_key=mcq["correct_key"],
                mcq_explanation=mcq["explanation"],
                extra_fields=extra_fields,
            )

        # Standard / Vocab / Kanji / Grammar / Generic schema
        term = ""
        for key in ["expression", "kanji", "grammartitle", "front", "word", "vocabulary", "term", "từ", "question"]:
            if field_map.get(key):
                term = _clean_html_text(field_map[key])
                break
        if not term and fields:
            for raw in fields:
                cand = _clean_html_text(raw)
                if cand:
                    term = cand
                    break

        phonetic = ""
        for key in ["reading", "onkun", "furigana", "phonetic", "hiragana", "katakana", "cách đọc", "phát âm"]:
            if field_map.get(key):
                phonetic = _clean_html_text(field_map[key])
                break

        meaning = ""
        for key in ["meaning", "usage", "back", "definition", "vietnamese", "nghĩa", "nghia", "answer"]:
            if field_map.get(key):
                meaning = _clean_html_text(field_map[key])
                break
        if not meaning:
            for item in extra_fields:
                if item["value"] != term and item["value"] != phonetic:
                    meaning = item["value"]
                    break

        # Separate inline "pattern => meaning" titles so the front face doesn't spoil the answer
        if "=>" in term:
            left_term, right_meaning = [p.strip() for p in term.split("=>", 1)]
            if left_term and right_meaning:
                term = left_term
                if meaning:
                    if right_meaning.lower() not in meaning.lower():
                        meaning = f"{right_meaning} — {meaning}"
                else:
                    meaning = right_meaning

        examples: List[str] = []
        example_raw = ""
        for key in ["example", "examples", "sentence", "sentences", "ví dụ", "vidu", "notes"]:
            if field_map.get(key):
                example_raw = field_map[key]
                break
        if example_raw:
            parts = re.split(r"(?:•|\n\n|<br\s*/?>\s*<br\s*/?>)", example_raw)
            for part in parts:
                clean_p = _clean_html_text(part)
                if clean_p and len(clean_p) > 2:
                    examples.append(clean_p)

        level_tag = ""
        for key in ["level", "tag", "n", "jlpt", "chương"]:
            if field_map.get(key):
                level_tag = _clean_html_text(field_map[key])
                break
        if not level_tag and note.tags:
            for t in note.tags:
                if re.match(r"^N[1-5]$", str(t), re.I):
                    level_tag = str(t).upper()
                    break

        return CleanCardView(
            term=term,
            phonetic=phonetic,
            meaning=meaning,
            examples=examples,
            audio_url=None,
            image_url=image_url,
            level_tag=level_tag,
            notes="",
            card_format="standard",
            extra_fields=extra_fields,
        )

    @staticmethod
    async def increase_daily_limit(
        db: AsyncSession,
        user_id: str,
        deck_id: Optional[int],
        amount: int = 10,
    ) -> int:
        """
        Persistently increase today's new card quota for (user, deck, day) in DB.
        Guarantees `amount` additional new cards become available even if the user
        already studied more than the base daily limit earlier today.
        """
        _, today_days, day_start_dt = StudyService.get_day_timing()
        cfg_limits = await StudyService.load_deck_config(db, user_id, deck_id)

        conditions = [Card.user_id == user_id]
        if deck_id:
            deck_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)
            conditions.append(Card.deck_id.in_(deck_ids))

        first_seen_today = (
            select(Revlog.card_id)
            .join(Card, Card.id == Revlog.card_id)
            .where(
                Revlog.user_id == user_id,
                Revlog.review_type != int(ReviewType.GAME_QUIZ),
                *conditions,
            )
            .group_by(Revlog.card_id)
            .having(func.min(Revlog.created_at) >= day_start_dt)
            .subquery()
        )
        new_done_today = (
            await db.execute(select(func.count()).select_from(first_seen_today))
        ).scalar() or 0

        target_deck_key = deck_id or 0
        progress = (
            await db.execute(
                select(DailyDeckProgress).where(
                    DailyDeckProgress.user_id == user_id,
                    DailyDeckProgress.deck_id == target_deck_key,
                    DailyDeckProgress.day_num == today_days,
                )
            )
        ).scalars().first()

        if progress is None:
            progress = DailyDeckProgress(
                user_id=user_id,
                deck_id=target_deck_key,
                day_num=today_days,
                extra_new_quota=0,
                extra_review_quota=0,
                study_time_ms=0,
            )
            db.add(progress)
            await db.flush()

        current_limit = cfg_limits.new_per_day + (progress.extra_new_quota or 0)
        new_target_limit = max(current_limit, new_done_today) + amount
        progress.extra_new_quota = max(0, new_target_limit - cfg_limits.new_per_day)
        await db.commit()

        return max(0, new_target_limit - new_done_today)

    # ------------------------------------------------------------------
    # Deck configuration & card state helpers
    # ------------------------------------------------------------------
    @staticmethod
    def config_to_params(cfg: Optional[DeckConfig], default_fsrs: bool = True) -> DeckConfigParams:
        """Map a DeckConfig DB row to scheduler parameters."""
        if cfg is None:
            return DeckConfigParams(fsrs_enabled=default_fsrs)
        defaults = DeckConfigParams(fsrs_enabled=default_fsrs)
        return DeckConfigParams(
            new_per_day=cfg.new_per_day,
            reviews_per_day=cfg.reviews_per_day,
            learning_steps=cfg.learning_steps if cfg.learning_steps is not None else defaults.learning_steps,
            relearning_steps=cfg.relearning_steps if cfg.relearning_steps is not None else defaults.relearning_steps,
            graduating_interval=cfg.graduating_interval,
            easy_interval=cfg.easy_interval,
            starting_ease=cfg.starting_ease,
            fsrs_enabled=cfg.fsrs_enabled,
            fsrs_params=cfg.fsrs_params,
            desired_retention=cfg.desired_retention,
            leech_threshold=cfg.leech_threshold,
            leech_action=cfg.leech_action,
        )

    @staticmethod
    async def load_deck_config(
        db: AsyncSession, user_id: str, deck_id: Optional[int]
    ) -> DeckConfigParams:
        """
        Load scheduling options for a deck, walking up parent::child decks if needed,
        and falling back to user's preferred_scheduler when no custom config exists.
        """
        user = await db.get(User, user_id)
        default_fsrs = (user.preferred_scheduler == "fsrs") if user else True

        if not deck_id:
            # If user has a default config preset without deck, still respect preferred_scheduler
            return DeckConfigParams(fsrs_enabled=default_fsrs)

        deck = await db.get(Deck, deck_id)
        if not deck or deck.user_id != user_id:
            return DeckConfigParams(fsrs_enabled=default_fsrs)

        if deck.config_id:
            cfg = await db.get(DeckConfig, deck.config_id)
            if cfg and cfg.user_id == user_id:
                return StudyService.config_to_params(cfg, default_fsrs=default_fsrs)

        # Walk up ancestor deck names ("Parent::Child")
        name_parts = deck.name.split("::")
        while len(name_parts) > 1:
            name_parts.pop()
            parent_name = "::".join(name_parts)
            parent_deck = (
                await db.execute(
                    select(Deck).where(Deck.user_id == user_id, Deck.name == parent_name)
                )
            ).scalars().first()
            if parent_deck and parent_deck.config_id:
                cfg = await db.get(DeckConfig, parent_deck.config_id)
                if cfg and cfg.user_id == user_id:
                    return StudyService.config_to_params(cfg, default_fsrs=default_fsrs)

        return DeckConfigParams(fsrs_enabled=default_fsrs)

    @staticmethod
    def card_to_state(card: Card) -> CardState:
        return CardState(
            card_id=card.id,
            card_type=card.type,
            queue=card.queue,
            due=card.due,
            interval=card.ivl,
            factor=card.factor,
            reps=card.reps,
            lapses=card.lapses,
            left=card.left,
            fsrs_stability=card.fsrs_stability,
            fsrs_difficulty=card.fsrs_difficulty,
        )

    @staticmethod
    def _learning_due_condition(now_ts: int, today_days: int, ahead_secs: int = 0):
        """Intraday learning (queue 1, due = timestamp) or interday learning (queue 3, due = day)."""
        return or_(
            and_(Card.queue == 1, Card.due <= now_ts + ahead_secs),
            and_(Card.queue == 3, Card.due <= today_days),
        )

    @staticmethod
    def _uses_raw_template(qfmt: str, afmt: str) -> bool:
        tpl = f"{qfmt}\n{afmt}".lower()
        return "{{cloze:" in tpl or "{{type:" in tpl

    # ------------------------------------------------------------------
    # Queue
    # ------------------------------------------------------------------
    @staticmethod
    async def get_next_queued_card(
        db: AsyncSession,
        user_id: str,
        deck_id: Optional[int] = None,
        filter_mode: str = "all",
        mode: str = "srs",
    ) -> StudyQueueResponse:
        now_ts, today_days, day_start_dt = StudyService.get_day_timing()
        cfg_limits = await StudyService.load_deck_config(db, user_id, deck_id)

        conditions = [Card.user_id == user_id, Card.queue != -1]
        if deck_id:
            deck_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)
            conditions.append(Card.deck_id.in_(deck_ids))

        revlog_scope = [
            Revlog.user_id == user_id,
            Revlog.review_type != int(ReviewType.GAME_QUIZ),
            *conditions,
        ]

        first_seen_today = (
            select(Revlog.card_id)
            .join(Card, Card.id == Revlog.card_id)
            .where(and_(*revlog_scope))
            .group_by(Revlog.card_id)
            .having(func.min(Revlog.created_at) >= day_start_dt)
            .subquery()
        )
        new_done_today = (
            await db.execute(select(func.count()).select_from(first_seen_today))
        ).scalar() or 0

        review_done_stmt = (
            select(func.count(Revlog.id))
            .join(Card, Card.id == Revlog.card_id)
            .where(
                and_(
                    *revlog_scope,
                    Revlog.created_at >= day_start_dt,
                    Revlog.review_type == int(ReviewType.REVIEW),
                )
            )
        )
        review_done_today = (await db.execute(review_done_stmt)).scalar() or 0

        # Load DB-persisted bonus for (user, deck_id or 0, today_days)
        progress = (
            await db.execute(
                select(DailyDeckProgress).where(
                    DailyDeckProgress.user_id == user_id,
                    DailyDeckProgress.deck_id == (deck_id or 0),
                    DailyDeckProgress.day_num == today_days,
                )
            )
        ).scalars().first()
        extra_new = progress.extra_new_quota if progress else 0
        extra_rev = progress.extra_review_quota if progress else 0

        active_new_deck_ids: Optional[List[int]] = None
        active_due_deck_ids: Optional[List[int]] = None

        if deck_id is None and filter_mode != "lapsed_only":
            # Global "Học thẻ ngay": respect every deck's per-deck daily quotas (skip 0-goal decks)
            tree = await DeckService.get_user_decks_tree(db, user_id)
            leaves: List[Any] = []

            def _collect_leaves(nodes):
                for n in nodes:
                    if not n.children:
                        leaves.append(n)
                    else:
                        _collect_leaves(n.children)

            _collect_leaves(tree)
            active_new_deck_ids = [n.id for n in leaves if (n.counts.new or 0) > 0]
            active_due_deck_ids = [n.id for n in leaves if (n.counts.due or 0) > 0]
            remaining_new_quota = sum((n.counts.new or 0) for n in leaves)
            remaining_review_quota = sum((n.counts.due or 0) for n in leaves)
        else:
            effective_new_limit = cfg_limits.new_per_day + extra_new
            effective_rev_limit = cfg_limits.reviews_per_day + extra_rev
            remaining_new_quota = max(0, effective_new_limit - new_done_today)
            remaining_review_quota = max(0, effective_rev_limit - review_done_today)

        async def count(*extra) -> int:
            return (await db.execute(select(func.count(Card.id)).where(and_(*conditions, *extra)))).scalar() or 0

        new_scope = [Card.queue == 0]
        if active_new_deck_ids is not None:
            new_scope.append(Card.deck_id.in_(active_new_deck_ids or [-1]))
        due_scope = [Card.queue == 2, Card.due <= today_days]
        if active_due_deck_ids is not None:
            due_scope.append(Card.deck_id.in_(active_due_deck_ids or [-1]))

        new_available = await count(*new_scope)
        learning_available = await count(
            StudyService._learning_due_condition(now_ts, today_days, LEARN_AHEAD_SECS)
        )
        due_available = await count(*due_scope)

        user_counts = {
            "new": min(new_available, remaining_new_quota),
            "learning": learning_available,
            "due": min(due_available, remaining_review_quota),
        }

        load_opts = (
            selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.templates),
            selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
            selectinload(Card.deck),
        )

        async def first(*where, order_by) -> Optional[Card]:
            stmt = select(Card).options(*load_opts).where(and_(*conditions, *where)).order_by(*order_by).limit(1)
            return (await db.execute(stmt)).scalars().first()

        card = None
        ai_reason = None
        if filter_mode == "lapsed_only":
            # Exclude weak cards already passed today (unless currently in active learning due now)
            passed_today_ids = select(Revlog.card_id).where(
                Revlog.user_id == user_id,
                Revlog.created_at >= day_start_dt,
                Revlog.review_type != int(ReviewType.GAME_QUIZ),
                Revlog.rating > 1,
            )
            weak_cond = StudyService.weak_cards_condition(user_id)
            card = await first(
                weak_cond,
                or_(
                    ~Card.id.in_(passed_today_ids),
                    StudyService._learning_due_condition(now_ts, today_days),
                ),
                order_by=(Card.lapses.desc(), Card.due.asc(), Card.id.asc()),
            )
            # Also update learning/due badge visibility if weak cards exist
            if card is None:
                user_counts = {"new": 0, "learning": 0, "due": 0}
        else:
            if filter_mode != "new_only":
                card = await first(
                    StudyService._learning_due_condition(now_ts, today_days),
                    order_by=(Card.queue, Card.due),
                )
            if not card and filter_mode in ("all", "due_only") and remaining_review_quota > 0:
                card = await first(*due_scope, order_by=(Card.due,))
            if not card and filter_mode in ("all", "new_only") and remaining_new_quota > 0:
                if mode == "knowledge" and deck_id:
                    card, ai_reason = await KnowledgeStudyOrder.next_new_card_with_reason(db, user_id, deck_id)
                else:
                    card = await first(*new_scope, order_by=(Card.due, Card.id))
            if not card and filter_mode == "all":
                card = await first(
                    Card.queue == 1, Card.due <= now_ts + LEARN_AHEAD_SECS, order_by=(Card.due,)
                )

        if not card:
            return StudyQueueResponse(
                card=None,
                remaining_counts=user_counts,
                raw_new_available=new_available,
                filter_mode=filter_mode,
            )

        note = card.note
        notetype = note.notetype
        template = None
        for tmpl in notetype.templates:
            if tmpl.ord == card.ord:
                template = tmpl
                break
        if not template and notetype.templates:
            template = notetype.templates[0]

        fields_dict: Dict[str, str] = {}
        ordered_fields = sorted(notetype.fields, key=lambda f: f.ord)
        for idx, fld in enumerate(ordered_fields):
            fields_dict[fld.name] = note.fields[idx] if idx < len(note.fields) else ""

        qfmt = template.qfmt if template else "{{Front}}"
        afmt = template.afmt if template else "{{FrontSide}}<hr id=answer>{{Back}}"
        deck_name = card.deck.name if card.deck else "Default"
        renderer = TemplateRenderer(media_base_url=f"/media/{user_id}")
        rendered_dict = renderer.render_card(
            qfmt=qfmt,
            afmt=afmt,
            fields=fields_dict,
            css=notetype.css or "",
            card_ord=card.ord,
            special_fields={
                "Tags": " ".join(note.tags or []),
                "Deck": deck_name,
                "Subdeck": deck_name.split("::")[-1],
                "Card": template.name if template else f"Card {card.ord + 1}",
                "Type": notetype.name,
                "CardFlag": f"flag{card.flags}" if card.flags else "",
            },
        )

        clean_data = None
        if not StudyService._uses_raw_template(qfmt, afmt):
            clean_data = StudyService.extract_clean_card_data(
                card=card, note=note, user_id=user_id, media_dir=settings.MEDIA_DIR
            )
            if not clean_data.term:
                clean_data = None

        card_cfg = await StudyService.load_deck_config(db, user_id, card.deck_id)
        intervals = get_scheduler(card_cfg).describe_next_intervals(
            StudyService.card_to_state(card), now_ts, today_days
        )

        card_detail = CardDetailResponse(
            id=card.id,
            deck_id=card.deck_id,
            deck_name=deck_name,
            note_id=card.note_id,
            ord=card.ord,
            type=card.type,
            queue=card.queue,
            due=card.due,
            ivl=card.ivl,
            factor=card.factor,
            reps=card.reps,
            lapses=card.lapses,
            fields=fields_dict,
            tags=note.tags if note.tags else [],
            rendered=CardRenderedView(
                front_html=rendered_dict["front_html"],
                back_html=rendered_dict["back_html"],
                css=rendered_dict["css"],
            ),
            clean_data=clean_data,
            next_intervals=intervals,
            ai_reason=ai_reason,
        )

        return StudyQueueResponse(
            card=card_detail,
            remaining_counts=user_counts,
            raw_new_available=new_available,
            filter_mode=filter_mode,
        )

    # ------------------------------------------------------------------
    # Answer
    # ------------------------------------------------------------------
    @staticmethod
    async def submit_card_answer(
        db: AsyncSession,
        user: User,
        card_id: int,
        rating_val: int,
        time_taken_ms: int = 0,
    ) -> CardAnswerResponse:
        stmt = (
            select(Card)
            .options(selectinload(Card.note))
            .where(Card.id == card_id, Card.user_id == user.id)
        )
        res = await db.execute(stmt)
        card = res.scalars().first()
        if not card:
            raise ValueError(f"Không tìm thấy thẻ {card_id}.")

        now_ts, today_days, _ = StudyService.get_day_timing()
        safe_time_ms = max(0, min(int(time_taken_ms or 0), 300_000))

        cfg_params = await StudyService.load_deck_config(db, user.id, card.deck_id)
        sched = get_scheduler(cfg_params)
        card_state = StudyService.card_to_state(card)

        schedule_res = sched.schedule(
            card=card_state,
            rating=Rating(rating_val),
            now_ts=now_ts,
            today_day=today_days,
            time_taken_ms=safe_time_ms,
        )

        card.type = schedule_res.card_type
        card.queue = schedule_res.queue
        card.due = schedule_res.due
        card.ivl = schedule_res.interval
        card.factor = schedule_res.factor
        card.reps = schedule_res.reps
        card.lapses = schedule_res.lapses
        card.left = schedule_res.left
        if schedule_res.fsrs_stability is not None:
            card.fsrs_stability = schedule_res.fsrs_stability
            card.fsrs_difficulty = schedule_res.fsrs_difficulty
        elif not cfg_params.fsrs_enabled:
            card.fsrs_stability = None
            card.fsrs_difficulty = None

        if schedule_res.is_leech:
            tags = list(card.note.tags or []) if card.note else []
            if "leech" not in tags:
                tags.append("leech")
                card.note.tags = tags

        db.add(
            Revlog(
                user_id=user.id,
                card_id=card.id,
                rating=rating_val,
                new_ivl=schedule_res.interval,
                last_ivl=card_state.interval,
                factor=schedule_res.factor,
                time_taken_ms=safe_time_ms,
                review_type=int(schedule_res.review_type),
                created_at=datetime.utcnow(),
            )
        )

        # Track study time per deck per day in DB
        if safe_time_ms > 0:
            prog = (
                await db.execute(
                    select(DailyDeckProgress).where(
                        DailyDeckProgress.user_id == user.id,
                        DailyDeckProgress.deck_id == card.deck_id,
                        DailyDeckProgress.day_num == today_days,
                    )
                )
            ).scalars().first()
            if prog is None:
                prog = DailyDeckProgress(
                    user_id=user.id,
                    deck_id=card.deck_id,
                    day_num=today_days,
                    extra_new_quota=0,
                    extra_review_quota=0,
                    study_time_ms=safe_time_ms,
                )
                db.add(prog)
            else:
                prog.study_time_ms = (prog.study_time_ms or 0) + safe_time_ms

        xp_gain = 15 if rating_val > 1 else 5
        user.xp += xp_gain
        study_day = date(1970, 1, 1) + timedelta(days=today_days)
        if user.last_study_date != study_day:
            if user.last_study_date == study_day - timedelta(days=1):
                user.streak_days += 1
            else:
                user.streak_days = 1
            user.last_study_date = study_day

        await db.commit()

        return CardAnswerResponse(
            card_id=card.id,
            rating=rating_val,
            new_interval=card.ivl,
            due=card.due,
            xp_awarded=xp_gain,
            streak_days=user.streak_days,
        )

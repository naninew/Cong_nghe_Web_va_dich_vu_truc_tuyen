"""
Quiz Game Engine Service.
Generates 4-option quiz questions (supporting both native MCQ decks like GPLX
and dynamic distractor selection for flashcard decks), calculates weighted XP,
combo streaks, and bi-directional SRS synchronization. Audio is disabled system-wide.
"""

import re
import uuid
import random
import html as html_lib
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import and_, func

from ..core.config import settings
from ..core.cache import cache_store

_QUIZ_CACHE_PREFIX = "memora:quiz_session:"
_QUIZ_CACHE_TTL = 7200
from ..models.user import User
from ..models.card import Card, Note
from ..models.notetype import Notetype, NotetypeField
from ..models.game import GameSession, GameSessionAnswer
from ..schemas.study import (
    QuizOption,
    QuizQuestion,
    StartGameResponse,
    SubmitGameAnswerResponse,
    FinishGameResponse,
)
from .study_service import StudyService, _detect_mcq_fields, _extract_image_url
from .deck_service import DeckService
from .kn.vector_store import VectorStore
from ..anki_core.models import Rating

# In-memory store for active quiz sessions (session_id -> dict with correct answers & state)
active_quiz_cache: Dict[str, Dict[str, Any]] = {}


def _clean_text(text: Optional[str]) -> str:
    """Strip HTML tags, sound markers, and normalize whitespace."""
    if not text:
        return ""
    s = re.sub(r"\[sound:[^\]]*\]", "", text, flags=re.IGNORECASE)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"</?(?:p|div|li)[^>]*>", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", "", s)
    s = html_lib.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _extract_card_info(
    card: Card,
    user_id: str,
    question_field: Optional[str] = None,
    answer_field: Optional[str] = None,
    hint_field: Optional[str] = None,
) -> Dict[str, Any]:
    """Dynamically resolve Question, Answer, Hint, Image, or Native MCQ options."""
    note = card.note
    fields = note.fields if note else []
    fields_by_name: Dict[str, str] = {}
    if note and note.notetype and note.notetype.fields:
        ordered_f = sorted(note.notetype.fields, key=lambda f: f.ord)
        for idx, fld in enumerate(ordered_f):
            val = fields[idx] if idx < len(fields) else ""
            fields_by_name[fld.name] = val
            fields_by_name[fld.name.lower()] = val

    image_url = _extract_image_url(fields, user_id, settings.MEDIA_DIR)

    # Check native MCQ only when user didn't pick custom fields
    if not question_field and not answer_field:
        mcq = _detect_mcq_fields(fields_by_name, user_id, settings.MEDIA_DIR)
        if mcq:
            correct_opt = next(
                (o for o in mcq["options"] if o.key == mcq["correct_key"]),
                mcq["options"][0],
            )
            prompt = f"{mcq['title_prefix']}: {mcq['question']}" if mcq["title_prefix"] else mcq["question"]
            return {
                "is_native_mcq": True,
                "question": prompt,
                "answer": correct_opt.label,
                "hint": mcq["explanation"],
                "image_url": image_url,
                "mcq_options": mcq["options"],
                "mcq_correct_key": mcq["correct_key"],
            }

    # Dynamic standard card extraction
    q_val = None
    if question_field and question_field in fields_by_name:
        q_val = fields_by_name[question_field]
    elif question_field and question_field.lower() in fields_by_name:
        q_val = fields_by_name[question_field.lower()]

    if not q_val:
        for alias in ["front", "question", "câu hỏi", "kanji", "expression", "grammartitle", "từ vựng", "word", "vocabulary", "term", "item"]:
            if fields_by_name.get(alias):
                q_val = fields_by_name[alias]
                break
    if not q_val and len(fields) > 0:
        q_val = fields[0]

    a_val = None
    if answer_field and answer_field in fields_by_name:
        a_val = fields_by_name[answer_field]
    elif answer_field and answer_field.lower() in fields_by_name:
        a_val = fields_by_name[answer_field.lower()]

    if not a_val:
        for alias in ["back", "meaning", "usage", "answer", "đáp án đúng", "definition", "nghĩa", "ý nghĩa", "translation", "explanation"]:
            if fields_by_name.get(alias):
                a_val = fields_by_name[alias]
                break
    if not a_val and len(fields) > 2 and fields[2]:
        a_val = fields[2]
    elif not a_val and len(fields) > 1 and fields[1]:
        a_val = fields[1]

    h_val = None
    if hint_field and hint_field in fields_by_name:
        h_val = fields_by_name[hint_field]
    elif hint_field and hint_field.lower() in fields_by_name:
        h_val = fields_by_name[hint_field.lower()]

    if not h_val:
        for alias in ["hint", "example", "examples", "reading", "onkun", "furigana", "sentence", "câu ví dụ", "ví dụ", "notes", "gợi ý", "chương"]:
            if fields_by_name.get(alias):
                h_val = fields_by_name[alias]
                break
    if not h_val and len(fields) > 1 and fields[1] != a_val and fields[1] != q_val:
        h_val = fields[1]

    return {
        "is_native_mcq": False,
        "question": _clean_text(q_val or f"Thẻ #{card.id}"),
        "answer": _clean_text(a_val or "Đáp án"),
        "hint": _clean_text(h_val or ""),
        "image_url": image_url,
        "mcq_options": [],
        "mcq_correct_key": None,
    }


def compute_quiz_xp(
    card_lapses: int,
    card_factor: int,
    card_queue: int,
    response_time_ms: int,
    combo: int,
    mode: str,
) -> tuple[int, int, str]:
    """
    Compute (points, xp_earned, breakdown_text) for a correct quiz answer.

    XP uses explicit weights:
    - Base: 10 XP
    - Difficulty bonus: +8 for lapsed/hard cards (lapses > 0 or factor < 2200), +4 for learning/review, +0 for new
    - Speed bonus: +5 (<3s), +3 (<6s), +1 (<10s)
    - Mode multiplier: classic=1.0, lapsed_only=1.2, speed_blitz=1.25, survival=1.3
    - Combo bonus: min(15, combo * 2)
    """
    speed_points = max(0, int((15000 - max(0, response_time_ms)) / 300))
    points = 100 + speed_points

    base_xp = 10
    if card_lapses > 0 or (card_queue == 2 and card_factor < 2200):
        diff_bonus = 8
    elif card_queue in (1, 2, 3):
        diff_bonus = 4
    else:
        diff_bonus = 0

    if response_time_ms < 3000:
        speed_xp = 5
    elif response_time_ms < 6000:
        speed_xp = 3
    elif response_time_ms < 10000:
        speed_xp = 1
    else:
        speed_xp = 0

    mult_map = {
        "classic": 1.0,
        "lapsed_only": 1.2,
        "speed_blitz": 1.25,
        "survival": 1.3,
    }
    mult = mult_map.get(mode, 1.0)
    combo_bonus = min(15, combo * 2)

    xp_earned = round((base_xp + diff_bonus + speed_xp) * mult + combo_bonus)
    parts = [f"Cơ bản {base_xp}"]
    if diff_bonus:
        parts.append(f"Độ khó +{diff_bonus}")
    if speed_xp:
        parts.append(f"Tốc độ +{speed_xp}")
    if mult != 1.0:
        parts.append(f"Hệ số chế độ ×{mult}")
    if combo_bonus:
        parts.append(f"Chuỗi +{combo_bonus}")
    breakdown = " · ".join(parts)
    return points, xp_earned, breakdown


class GameService:

    @staticmethod
    async def get_available_fields(
        db: AsyncSession,
        user_id: str,
        deck_id: Optional[int] = None,
    ) -> List[str]:
        """Return distinct available note field names for a deck (or all user decks)."""
        if deck_id:
            child_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)
            nt_stmt = (
                select(Note.notetype_id)
                .join(Card, Card.note_id == Note.id)
                .where(Card.user_id == user_id, Card.deck_id.in_(child_ids))
                .distinct()
            )
        else:
            nt_stmt = select(Notetype.id).where(Notetype.user_id == user_id)

        notetype_ids = [row[0] for row in (await db.execute(nt_stmt)).all()]
        if not notetype_ids:
            return []

        fld_stmt = (
            select(NotetypeField.name)
            .where(NotetypeField.notetype_id.in_(notetype_ids))
            .order_by(NotetypeField.ord.asc(), NotetypeField.id.asc())
        )
        seen = set()
        fields: List[str] = []
        for (name,) in (await db.execute(fld_stmt)).all():
            if name and name not in seen:
                seen.add(name)
                fields.append(name)
        return fields

    @staticmethod
    async def start_quiz_session(
        db: AsyncSession,
        user_id: str,
        deck_id: Optional[int] = None,
        total_questions: int = 10,
        srs_sync: bool = True,
        mode: str = "classic",
        direction: str = "front_to_back",
        question_field: Optional[str] = None,
        answer_field: Optional[str] = None,
        hint_field: Optional[str] = None,
        smart_distractors: bool = True,
    ) -> StartGameResponse:
        if direction == "custom":
            selected_custom = [
                f.strip().lower() for f in [question_field, answer_field, hint_field] if f and f.strip()
            ]
            if not question_field or not answer_field:
                raise ValueError("Vui lòng chọn cả Trường câu hỏi và Trường đáp án.")
            if len(selected_custom) != len(set(selected_custom)):
                raise ValueError("Các trường Câu hỏi, Đáp án và Gợi ý không được trùng nhau.")

        conditions = [Card.user_id == user_id, Card.queue != -1]

        if deck_id:
            child_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)
            conditions.append(Card.deck_id.in_(child_ids))

        if mode == "lapsed_only":
            conditions.append(StudyService.weak_cards_condition(user_id))

        sample_limit = max(200, total_questions * 4)
        stmt = (
            select(Card)
            .options(
                selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
            )
            .where(and_(*conditions))
            .order_by(func.random())
            .limit(sample_limit)
        )
        cards = (await db.execute(stmt)).scalars().all()

        if len(cards) < 4 and mode == "lapsed_only":
            # In weak-card mode, if user has fewer than 4 weak cards, allow 1-3 weak cards
            # supplemented by distractor pool from the same deck/library
            if len(cards) == 0:
                raise ValueError("Bạn chưa có thẻ yếu nào trong phạm vi này để luyện tập.")
        elif len(cards) < 4:
            all_stmt = (
                select(Card)
                .options(
                    selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
                )
                .where(Card.user_id == user_id, Card.queue != -1)
                .order_by(func.random())
                .limit(sample_limit)
            )
            cards = (await db.execute(all_stmt)).scalars().all()

        if len(cards) == 0:
            raise ValueError("Không có thẻ nào trong bộ thẻ này để tạo Quiz.")

        # Ensure distractor pool exists for non-native-MCQ cards
        distractor_pool_cards = list(cards)
        if len(distractor_pool_cards) < 4:
            extra_stmt = (
                select(Card)
                .options(selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields))
                .where(Card.user_id == user_id, Card.queue != -1)
                .order_by(func.random())
                .limit(20)
            )
            extra_cards = (await db.execute(extra_stmt)).scalars().all()
            seen_ids = {c.id for c in distractor_pool_cards}
            for ec in extra_cards:
                if ec.id not in seen_ids:
                    distractor_pool_cards.append(ec)
                    seen_ids.add(ec.id)

        srs_tag = "srs" if srs_sync else "nosrs"
        session = GameSession(
            user_id=user_id,
            deck_id=deck_id or cards[0].deck_id,
            game_type=f"quiz-{mode}-{direction}-{srs_tag}",
            total_questions=min(total_questions, len(cards)),
            created_at=datetime.utcnow(),
        )
        db.add(session)
        await db.commit()

        chosen_cards = random.sample(cards, min(total_questions, len(cards)))
        questions: List[QuizQuestion] = []
        session_cache: Dict[int, Dict[str, Any]] = {}

        all_card_info: Dict[int, Dict[str, Any]] = {
            c.id: _extract_card_info(c, user_id, question_field, answer_field, hint_field)
            for c in distractor_pool_cards
        }
        scope_deck_ids = list({c.deck_id for c in distractor_pool_cards})
        vector_store = VectorStore(db) if smart_distractors else None

        for card in chosen_cards:
            info = all_card_info[card.id]
            q_text = info["question"]
            a_text = info["answer"]
            h_text = info["hint"]
            img_url = info["image_url"]
            ai_distractors_used = False

            if info["is_native_mcq"] and direction != "custom":
                prompt_text = q_text
                quiz_options = info["mcq_options"]
                correct_key = info["mcq_correct_key"]
                correct_opt = next((o for o in quiz_options if o.key == correct_key), quiz_options[0])
                correct_answer = correct_opt.label
                context_hint = h_text
                is_native_mcq = True
            else:
                is_native_mcq = False
                field_key = "question" if direction == "back_to_front" else "answer"
                if direction == "back_to_front":
                    prompt_text = a_text
                    correct_answer = q_text
                else:
                    prompt_text = q_text
                    correct_answer = a_text
                context_hint = h_text

                # AI Smart Distractors: query semantic nearest neighbours via pgvector/numpy
                semantic_candidates: List[str] = []
                if vector_store is not None and scope_deck_ids:
                    try:
                        neighbours = await vector_store.knn(
                            user_id=user_id,
                            deck_ids=scope_deck_ids,
                            card_id=card.id,
                            k=12,
                            threshold=0.0,
                        )
                        if neighbours:
                            nbr_ids = [nid for nid, _ in neighbours]
                            missing_ids = [nid for nid in nbr_ids if nid not in all_card_info]
                            if missing_ids:
                                extra_nbr_stmt = (
                                    select(Card)
                                    .options(
                                        selectinload(Card.note)
                                        .selectinload(Note.notetype)
                                        .selectinload(Notetype.fields)
                                    )
                                    .where(Card.user_id == user_id, Card.id.in_(missing_ids))
                                )
                                for nc in (await db.execute(extra_nbr_stmt)).scalars().all():
                                    all_card_info[nc.id] = _extract_card_info(
                                        nc, user_id, question_field, answer_field, hint_field
                                    )
                            for nid in nbr_ids:
                                ci = all_card_info.get(nid)
                                if not ci:
                                    continue
                                val = ci[field_key]
                                if val and val != correct_answer and val not in semantic_candidates:
                                    semantic_candidates.append(val)
                                if len(semantic_candidates) >= 3:
                                    break
                    except Exception:
                        semantic_candidates = []

                other_candidates = [
                    ci[field_key]
                    for cid, ci in all_card_info.items()
                    if cid != card.id and ci[field_key] and ci[field_key] != correct_answer
                ]
                unique_candidates = list(dict.fromkeys(other_candidates))
                if len(semantic_candidates) >= 3:
                    distractors = semantic_candidates[:3]
                    ai_distractors_used = True
                else:
                    chosen_list = list(semantic_candidates)
                    remaining_pool = [c for c in unique_candidates if c not in chosen_list]
                    needed = 3 - len(chosen_list)
                    if len(remaining_pool) >= needed:
                        chosen_list.extend(random.sample(remaining_pool, needed))
                    else:
                        chosen_list.extend(remaining_pool)
                    while len(chosen_list) < 3:
                        chosen_list.append(f"Lựa chọn {len(chosen_list) + 1}")
                    distractors = chosen_list[:3]
                    ai_distractors_used = len(semantic_candidates) > 0

                all_opts = [correct_answer] + distractors
                random.shuffle(all_opts)

                keys = ["A", "B", "C", "D"]
                correct_key = "A"
                quiz_options = []
                for idx, opt_text in enumerate(all_opts):
                    k = keys[idx]
                    if opt_text == correct_answer:
                        correct_key = k
                    quiz_options.append(QuizOption(key=k, label=opt_text))

            q_id = str(uuid.uuid4())
            questions.append(
                QuizQuestion(
                    question_id=q_id,
                    card_id=card.id,
                    prompt=prompt_text,
                    context_hint=context_hint,
                    image_url=img_url,
                    direction=direction,
                    options=quiz_options,
                    is_native_mcq=is_native_mcq,
                    ai_distractors_used=ai_distractors_used,
                )
            )

            session_cache[card.id] = {
                "correct_key": correct_key,
                "prompt": prompt_text,
                "correct_answer": correct_answer,
                "context_hint": context_hint,
                "direction": direction,
                "card_id": card.id,
                "srs_sync": srs_sync,
                "lapses": card.lapses or 0,
                "factor": card.factor or 2500,
                "queue": card.queue or 0,
                "answered": False,
            }

        payload = {
            "user_id": user_id,
            "srs_sync": srs_sync,
            "mode": mode,
            "cards": {str(k): v for k, v in session_cache.items()},
            "score": 0,
            "combo": 0,
            "correct_count": 0,
            "total_xp": 0,
            "start_time": datetime.utcnow().isoformat(),
        }
        active_quiz_cache[session.id] = payload
        await cache_store.set_json(f"{_QUIZ_CACHE_PREFIX}{session.id}", payload, ttl_seconds=_QUIZ_CACHE_TTL)

        return StartGameResponse(
            session_id=session.id,
            deck_id=session.deck_id,
            total_questions=len(questions),
            questions=questions,
        )

    @staticmethod
    async def submit_answer(
        db: AsyncSession,
        user: User,
        session_id: str,
        card_id: int,
        selected_key: str,
        response_time_ms: int = 0,
    ) -> SubmitGameAnswerResponse:
        session_data = await cache_store.get_json(f"{_QUIZ_CACHE_PREFIX}{session_id}")
        if not session_data:
            session_data = active_quiz_cache.get(session_id)
        if not session_data:
            raise ValueError("Phiên chơi không tồn tại hoặc đã hết hạn.")
        if session_data.get("user_id") != user.id:
            raise ValueError("Bạn không có quyền truy cập phiên chơi này.")

        card_info = session_data["cards"].get(str(card_id)) or session_data["cards"].get(card_id)
        if not card_info:
            raise ValueError(f"Thẻ {card_id} không thuộc phiên chơi này.")
        if card_info.get("answered"):
            raise ValueError("Câu hỏi này đã được trả lời rồi.")
        card_info["answered"] = True

        correct_key = card_info["correct_key"]
        is_correct = selected_key.upper() == correct_key

        points = 0
        xp_gained = 0
        combo_xp = 0
        breakdown = ""
        srs_updated = False
        srs_grade = "Không đồng bộ"

        if is_correct:
            session_data["combo"] += 1
            session_data["correct_count"] += 1
            combo = session_data["combo"]

            points, xp_gained, breakdown = compute_quiz_xp(
                card_lapses=card_info["lapses"],
                card_factor=card_info["factor"],
                card_queue=card_info["queue"],
                response_time_ms=response_time_ms,
                combo=combo,
                mode=session_data["mode"],
            )
            combo_xp = min(15, combo * 2)
            session_data["score"] += points
            session_data["total_xp"] += xp_gained

            if session_data["srs_sync"]:
                srs_res = await StudyService.submit_card_answer(
                    db=db,
                    user=user,
                    card_id=card_id,
                    rating_val=Rating.GOOD.value,
                    time_taken_ms=response_time_ms,
                )
                # Adjust user.xp so total gained equals xp_gained without double-counting StudyService's 15 XP
                diff_xp = xp_gained - srs_res.xp_awarded
                user.xp = max(0, user.xp + diff_xp)
                srs_updated = True
                srs_grade = "Tốt"
            else:
                user.xp += xp_gained

            explanation = f"Chính xác! {card_info['prompt']} ➔ {card_info['correct_answer']}."
        else:
            session_data["combo"] = 0
            if session_data["srs_sync"]:
                srs_res = await StudyService.submit_card_answer(
                    db=db,
                    user=user,
                    card_id=card_id,
                    rating_val=Rating.AGAIN.value,
                    time_taken_ms=response_time_ms,
                )
                xp_gained = srs_res.xp_awarded
                srs_updated = True
                srs_grade = "Quên"
            else:
                xp_gained = 0

            explanation = (
                f"Chưa đúng! Đáp án đúng là phương án {correct_key}: {card_info['correct_answer']}."
            )

        ans_record = GameSessionAnswer(
            session_id=session_id,
            card_id=card_id,
            user_answer=selected_key,
            is_correct=is_correct,
            response_time_ms=response_time_ms,
        )
        db.add(ans_record)
        await db.commit()
        active_quiz_cache[session_id] = session_data
        await cache_store.set_json(f"{_QUIZ_CACHE_PREFIX}{session_id}", session_data, ttl_seconds=_QUIZ_CACHE_TTL)

        return SubmitGameAnswerResponse(
            is_correct=is_correct,
            correct_key=correct_key,
            points_earned=points,
            xp_gained=xp_gained,
            combo_xp=combo_xp,
            current_combo=session_data["combo"],
            explanation=explanation,
            xp_breakdown=breakdown if is_correct else None,
            srs_updated=srs_updated,
            srs_grade=srs_grade,
        )

    @staticmethod
    async def finish_session(
        db: AsyncSession,
        session_id: str,
        user_id: Optional[str] = None,
    ) -> FinishGameResponse:
        stmt = select(GameSession).where(GameSession.id == session_id)
        session = (await db.execute(stmt)).scalars().first()
        if not session:
            raise ValueError("Không tìm thấy phiên chơi.")
        if user_id and session.user_id != user_id:
            raise PermissionError("Bạn không có quyền truy cập phiên chơi này.")

        session_data = await cache_store.pop_json(f"{_QUIZ_CACHE_PREFIX}{session_id}")
        local_data = active_quiz_cache.pop(session_id, None)
        if not session_data:
            session_data = local_data

        if session_data:
            raw_start = session_data.get("start_time")
            start_dt = (
                datetime.fromisoformat(raw_start)
                if isinstance(raw_start, str)
                else (raw_start or datetime.utcnow())
            )
            duration = max(0, int((datetime.utcnow() - start_dt).total_seconds()))
            session.score = session_data["score"]
            session.xp_earned = session_data["total_xp"]
            session.correct_count = session_data["correct_count"]
            session.duration_seconds = duration
        else:
            duration = session.duration_seconds

        await db.commit()

        total = session.total_questions if session.total_questions > 0 else 1
        accuracy = round((session.correct_count / total) * 100.0, 1)
        srs_sync = not (session.game_type or "").endswith("-nosrs")

        return FinishGameResponse(
            session_id=session.id,
            score=session.score,
            xp_earned=session.xp_earned,
            total_questions=session.total_questions,
            correct_count=session.correct_count,
            accuracy_percent=accuracy,
            duration_seconds=duration,
            srs_sync=srs_sync,
        )

    @staticmethod
    async def get_session_result(
        db: AsyncSession,
        user_id: str,
        session_id: str,
    ) -> FinishGameResponse:
        """Retrieve a completed quiz session result, verifying ownership."""
        stmt = select(GameSession).where(GameSession.id == session_id)
        session = (await db.execute(stmt)).scalars().first()
        if not session:
            raise ValueError("Không tìm thấy phiên chơi.")
        if session.user_id != user_id:
            raise PermissionError("Bạn không có quyền xem phiên chơi này.")

        total = session.total_questions if session.total_questions > 0 else 1
        accuracy = round((session.correct_count / total) * 100.0, 1)
        srs_sync = not (session.game_type or "").endswith("-nosrs")

        return FinishGameResponse(
            session_id=session.id,
            score=session.score,
            xp_earned=session.xp_earned,
            total_questions=session.total_questions,
            correct_count=session.correct_count,
            accuracy_percent=accuracy,
            duration_seconds=session.duration_seconds,
            srs_sync=srs_sync,
        )

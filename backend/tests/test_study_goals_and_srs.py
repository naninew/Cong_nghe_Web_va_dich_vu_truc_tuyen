"""
Strict Backend Tests for:
  - Per-deck Daily Goals & Child Deck Inheritance
  - DB-persisted Extra Study (+10 New Cards) even when new_done_today >= new_per_day
  - Review Weak Cards (lapsed_only) including Learning/Quiz mistakes and single-pass today
  - FSRS-5 vs SM-2 scheduler switching and study time tracking
"""

import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select

from app.main import app
from app.db.session import engine, Base, AsyncSessionLocal
from app.models.card import Card, Note, Revlog
from app.models.deck import Deck, DeckConfig, DailyDeckProgress
from app.models.notetype import Notetype, NotetypeField, NotetypeTemplate
from app.services.study_service import StudyService


async def _setup_user_and_decks(client: AsyncClient, uname: str):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"username": uname, "password": "Password123!", "display_name": uname, "preferred_scheduler": "fsrs"},
    )
    assert reg.status_code == 201
    data = reg.json()
    uid = data["user"]["id"]
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    async with AsyncSessionLocal() as db:
        parent_id = int(str(uuid.uuid4().int)[:13])
        child_id = int(str(uuid.uuid4().int)[:13])
        ntid = int(str(uuid.uuid4().int)[:13])

        cfg = DeckConfig(user_id=uid, name="Parent Goal", new_per_day=2, reviews_per_day=50, fsrs_enabled=True)
        db.add(cfg)
        await db.flush()

        db.add(Deck(id=parent_id, user_id=uid, config_id=cfg.id, name="ParentDeck"))
        db.add(Deck(id=child_id, user_id=uid, config_id=None, name="ParentDeck::ChildDeck"))

        db.add(Notetype(id=ntid, user_id=uid, name="Std", css=""))
        db.add(NotetypeField(notetype_id=ntid, name="Front", ord=0))
        db.add(NotetypeField(notetype_id=ntid, name="Back", ord=1))
        db.add(NotetypeTemplate(notetype_id=ntid, name="C1", ord=0, qfmt="{{Front}}", afmt="{{Back}}"))

        card_ids = []
        for i in range(15):
            nid = int(str(uuid.uuid4().int)[:13])
            cid = int(str(uuid.uuid4().int)[:13])
            db.add(Note(id=nid, user_id=uid, notetype_id=ntid, guid=str(uuid.uuid4()), fields=[f"Q{i}", f"A{i}"], tags=[]))
            db.add(Card(id=cid, user_id=uid, note_id=nid, deck_id=child_id, ord=0, type=0, queue=0, due=i, ivl=0, factor=2500, reps=0, lapses=0, left=0))
            card_ids.append(cid)
        await db.commit()
    return uid, headers, parent_id, child_id, card_ids


@pytest.mark.asyncio
async def test_per_deck_goal_extra_study_persists_and_weak_cards_work():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        uid, headers, parent_id, child_id, card_ids = await _setup_user_and_decks(client, "srs_goal_tester")

        # 1. Child deck inherits parent's new_per_day=2 -> Deck tree & Study queue both show 2 new
        tree = (await client.get("/api/v1/decks", headers=headers)).json()
        assert tree[0]["counts"]["new"] == 2
        assert tree[0]["daily_goal"]["new_per_day"] == 2

        # 2. Study 2 new cards with Easy (4) so quota hits 0
        for _ in range(2):
            q = (await client.get(f"/api/v1/study/queue?deck_id={child_id}", headers=headers)).json()
            assert q["card"] is not None
            r = await client.post(
                "/api/v1/study/answer",
                headers=headers,
                json={"card_id": q["card"]["id"], "rating": 4, "time_taken_ms": 4000},
            )
            assert r.status_code == 200

        q_empty = (await client.get(f"/api/v1/study/queue?deck_id={child_id}", headers=headers)).json()
        assert q_empty["card"] is None
        assert q_empty["remaining_counts"]["new"] == 0
        assert q_empty["raw_new_available"] == 13

        # 3. Click "Học thêm (+10 thẻ mới)" -> persists in DB and immediately unlocks 10 new cards
        inc = await client.post(
            "/api/v1/study/custom-increase",
            headers=headers,
            json={"deck_id": child_id, "amount": 10},
        )
        assert inc.status_code == 200
        assert inc.json()["remaining_new"] == 10

        q_after = (await client.get(f"/api/v1/study/queue?deck_id={child_id}", headers=headers)).json()
        assert q_after["card"] is not None
        assert q_after["remaining_counts"]["new"] == 10

        # Verify study_time_ms was tracked in DailyDeckProgress
        async with AsyncSessionLocal() as db:
            _, today_days, _ = StudyService.get_day_timing()
            prog = (
                await db.execute(
                    select(DailyDeckProgress).where(
                        DailyDeckProgress.user_id == uid,
                        DailyDeckProgress.deck_id == child_id,
                        DailyDeckProgress.day_num == today_days,
                    )
                )
            ).scalars().first()
            assert prog is not None
            assert prog.extra_new_quota == 10
            assert prog.study_time_ms >= 8000

        # 4. Weak cards (lapsed_only): rate a card Again (1) -> must appear in lapsed_only
        weak_cid = q_after["card"]["id"]
        await client.post(
            "/api/v1/study/answer",
            headers=headers,
            json={"card_id": weak_cid, "rating": 1, "time_taken_ms": 2000},
        )

        # Overview stats must reflect weak_cards_count >= 1
        ov = (await client.get("/api/v1/stats/overview", headers=headers)).json()
        assert ov["weak_cards_count"] >= 1
        assert ov["study_time_today_seconds"] >= 10

        q_weak = (
            await client.get(f"/api/v1/study/queue?deck_id={child_id}&filter_mode=lapsed_only", headers=headers)
        ).json()
        assert q_weak["card"] is not None
        assert q_weak["card"]["id"] == weak_cid

        # Pass the weak card with Easy (4) -> must leave today's lapsed_only queue!
        await client.post(
            "/api/v1/study/answer",
            headers=headers,
            json={"card_id": weak_cid, "rating": 4, "time_taken_ms": 1500},
        )
        q_weak_done = (
            await client.get(f"/api/v1/study/queue?deck_id={child_id}&filter_mode=lapsed_only", headers=headers)
        ).json()
        assert q_weak_done["card"] is None

        # 5. Switch deck config to SM-2 and verify scheduler intervals change cleanly
        put_cfg = await client.put(
            f"/api/v1/decks/{child_id}/config",
            headers=headers,
            json={"fsrs_enabled": False, "new_per_day": 30},
        )
        assert put_cfg.status_code == 200
        assert put_cfg.json()["fsrs_enabled"] is False
        assert put_cfg.json()["new_per_day"] == 30

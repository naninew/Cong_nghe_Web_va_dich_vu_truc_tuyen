"""
Comprehensive tests for the 3-9 month mock data generator and all core backend APIs
(Auth, Decks, Study Queue/Answer, Weak Cards, Stats Overview/Deck, Card Browser, Quiz Games,
and Knowledge Network) using the generated mock data.
"""

import uuid
from datetime import datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, Base, engine
from app.main import _ensure_schema_columns, app
from app.models.card import Card, Note, Revlog
from app.models.deck import DailyDeckProgress, Deck
from app.models.notetype import Notetype, NotetypeField, NotetypeTemplate
from app.models.user import User
from app.services.kn.embedding import EmbeddingService
from app.services.kn.graph_service import KnowledgeNetworkService
from app.services.study_service import StudyService
from scripts.seed_multi_user_mock import (
    DEFAULT_PW,
    _allocate_deck_archetypes,
    _build_study_calendar,
    _install_deterministic_kn_embedder,
    _reorganize_jp_decks_into_jlpt_and_specialized,
    seed_user_study_history,
    verify_seeded_invariants,
)


def _create_deck_with_cards_sync_helper(
    user: User,
    deck_name: str,
    nt_id: int,
    n_cards: int,
    prefix: str,
):
    deck_id = int(str(uuid.uuid4().int)[:13])
    deck = Deck(id=deck_id, user_id=user.id, name=deck_name, description=f"Mock {deck_name}")
    notes = []
    cards = []
    for i in range(n_cards):
        nid = int(str(uuid.uuid4().int)[:13])
        cid = int(str(uuid.uuid4().int)[:13])
        notes.append(
            Note(
                id=nid,
                user_id=user.id,
                notetype_id=nt_id,
                guid=str(uuid.uuid4()),
                fields=[f"{prefix}_term_{i}", f"{prefix}_meaning_{i}", f"Example for {prefix} #{i}"],
                tags=["mock", prefix.lower()],
            )
        )
        cards.append(
            Card(
                id=cid,
                user_id=user.id,
                note_id=nid,
                deck_id=deck_id,
                ord=0,
                type=0,
                queue=0,
                due=0,
                ivl=0,
                factor=2500,
                reps=0,
                lapses=0,
                left=0,
            )
        )
    return deck, notes, cards


def test_study_calendar_spans_and_breaks():
    _, today_days, _ = StudyService.get_day_timing()
    active, streak = _build_study_calendar(
        today_days=today_days,
        total_days=255,
        breaks_days_ago=[(236, 232), (195, 191), (148, 143), (96, 93), (48, 44)],
        single_skips_days_ago=[210, 120, 70, 22],
    )
    assert active[-1] == today_days
    assert active[0] == today_days - 254
    assert streak == 22  # 0..21 are unbroken; 22 is skipped
    # Verify break day is genuinely absent
    assert (today_days - 145) not in active
    assert (today_days - 46) not in active


@pytest.mark.parametrize("n_cards", [6, 8, 10, 15, 22, 60, 300, 1500])
def test_allocate_deck_archetypes_covers_all_states_and_min_30pct(n_cards: int):
    alloc = _allocate_deck_archetypes(n_cards, 0.35)
    assert sum(alloc.values()) == n_cards
    studied = n_cards - alloc["new"]
    assert studied / n_cards >= 0.30
    # Every active state must be present (non-zero)
    for k in ("new", "learning", "relearning", "strong"):
        assert alloc[k] >= 1, f"n={n_cards} missing {k}: {alloc}"
    if n_cards > 6:
        assert alloc["weak"] >= 1, f"n={n_cards} missing weak: {alloc}"
    assert alloc["well_learned"] + alloc["long_term"] >= 1
    # Dominant studied group must be Strong + Well-learned + Long-term
    mastery_group = alloc["strong"] + alloc["well_learned"] + alloc["long_term"]
    struggling_group = alloc["learning"] + alloc["relearning"] + alloc["weak"]
    assert mastery_group >= struggling_group


@pytest.mark.asyncio
async def test_reorganize_jp_decks_handles_fresh_apkg_names():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_schema_columns)

    async with AsyncSessionLocal() as db:
        u = User(
            username=f"jp_reorg_{uuid.uuid4().hex[:6]}",
            password_hash=hash_password(DEFAULT_PW),
            display_name="JP Reorg Tester",
            preferred_scheduler="fsrs",
        )
        db.add(u)
        await db.flush()

        nt_id = int(str(uuid.uuid4().int)[:13])
        db.add(Notetype(id=nt_id, user_id=u.id, name="JP Basic", css=""))
        db.add(NotetypeField(notetype_id=nt_id, name="Expression", ord=0))
        db.add(NotetypeField(notetype_id=nt_id, name="Meaning", ord=1))
        db.add(NotetypeField(notetype_id=nt_id, name="Example", ord=2))
        db.add(NotetypeTemplate(notetype_id=nt_id, name="Card 1", ord=0, qfmt="{{Expression}}", afmt="{{Meaning}}"))
        await db.flush()

        raw_names = [
            "Tiếng Nhật Tổng Hợp",
            "Tiếng Nhật Tổng Hợp::01. Từ vựng::N5",
            "Tiếng Nhật Tổng Hợp::02. Hán tự Kanji::N3",
            "Tiếng Nhật Tổng Hợp::03. Ngữ pháp::N3",
            "Tiếng Nhật Tổng Hợp::04. Chuyên ngành::Cơ khí::Thợ cơ khí chung",
            "Tiếng Nhật Tổng Hợp::05. Khác::Giới từ",
        ]
        for idx, dname in enumerate(raw_names):
            cnt = 0 if dname == "Tiếng Nhật Tổng Hợp" else 12
            dk, notes, cards = _create_deck_with_cards_sync_helper(u, dname, nt_id, cnt, f"JP{idx}")
            db.add(dk)
            db.add_all(notes)
            db.add_all(cards)
        await db.commit()

        await _reorganize_jp_decks_into_jlpt_and_specialized(db, u)

        decks_after = (await db.execute(select(Deck).where(Deck.user_id == u.id))).scalars().all()
        names_after = {d.name: d.id for d in decks_after}
        assert "JLPT N5::Từ vựng" in names_after
        assert "JLPT N3::Hán tự Kanji" in names_after
        assert "JLPT N3::Ngữ pháp" in names_after
        assert "Tiếng Nhật Chuyên ngành::Cơ khí" in names_after
        assert "Tiếng Nhật Mở rộng::Giới từ" in names_after
        assert "Tiếng Nhật Tổng Hợp" not in names_after

        for check_name in (
            "JLPT N5::Từ vựng",
            "JLPT N3::Hán tự Kanji",
            "JLPT N3::Ngữ pháp",
            "Tiếng Nhật Chuyên ngành::Cơ khí",
            "Tiếng Nhật Mở rộng::Giới từ",
        ):
            c_cnt = (
                await db.execute(select(func.count(Card.id)).where(Card.deck_id == names_after[check_name]))
            ).scalar()
            assert c_cnt == 12


@pytest.mark.asyncio
async def test_multi_user_3_to_9_month_seed_and_all_backend_apis():
    """
    Seed synthetic hocvien1/hocvien2/hocvien3-like accounts (FSRS & SM-2, varying deck sizes
    including tiny 6/8/10-card and medium 80/120-card decks), verify all invariants,
    then exercise every major backend REST API endpoint end-to-end.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_schema_columns)

    suffix = uuid.uuid4().hex[:6]
    u1_name = f"mock_u1_{suffix}"
    u2_name = f"mock_u2_{suffix}"
    u3_name = f"mock_u3_{suffix}"

    async with AsyncSessionLocal() as db:
        u1 = User(
            username=u1_name,
            email=f"{u1_name}@memora.local",
            password_hash=hash_password(DEFAULT_PW),
            display_name="Nguyễn Minh An",
            preferred_scheduler="fsrs",
            daily_goal=60,
        )
        u2 = User(
            username=u2_name,
            email=f"{u2_name}@memora.local",
            password_hash=hash_password(DEFAULT_PW),
            display_name="Trần Bảo Ngọc",
            preferred_scheduler="sm2",
            daily_goal=35,
        )
        u3 = User(
            username=u3_name,
            email=f"{u3_name}@memora.local",
            password_hash=hash_password(DEFAULT_PW),
            display_name="Lê Hoàng Nam",
            preferred_scheduler="fsrs",
            daily_goal=20,
        )
        db.add_all([u1, u2, u3])
        await db.flush()

        # Shared helper to build notetype + decks per user
        user_decks: dict[str, list[Deck]] = {u1_name: [], u2_name: [], u3_name: []}
        deck_specs = [
            (u1, [("JLPT N5::Từ vựng", 80), ("JLPT N3::Ngữ pháp", 100), ("Tiếng Nhật Chuyên ngành::Cơ khí", 6)]),
            (u2, [("600 câu GPLX B2 (2025)", 120), ("250 câu GPLX hạng A, A1::CHƯƠNG II", 10)]),
            (u3, [("Tiếng Anh Giao Tiếp::Cơ bản", 8)]),
        ]
        for usr, specs in deck_specs:
            nt_id = int(str(uuid.uuid4().int)[:13])
            db.add(Notetype(id=nt_id, user_id=usr.id, name=f"NT_{usr.username}", css=""))
            db.add(NotetypeField(notetype_id=nt_id, name="Front", ord=0))
            db.add(NotetypeField(notetype_id=nt_id, name="Back", ord=1))
            db.add(NotetypeField(notetype_id=nt_id, name="Example", ord=2))
            db.add(NotetypeTemplate(notetype_id=nt_id, name="Card 1", ord=0, qfmt="{{Front}}", afmt="{{Back}}"))
            await db.flush()

            for dname, n_cards in specs:
                dk, notes, cards = _create_deck_with_cards_sync_helper(usr, dname, nt_id, n_cards, dname[:4])
                db.add(dk)
                db.add_all(notes)
                db.add_all(cards)
                user_decks[usr.username].append(dk)
        await db.commit()

        # Build KN on u1's JLPT N3::Ngữ pháp using deterministic offline embedder
        n3_grammar = next(d for d in user_decks[u1_name] if d.name == "JLPT N3::Ngữ pháp")
        emb_service = EmbeddingService.instance()
        orig_encode = emb_service.encode_texts
        _install_deterministic_kn_embedder()
        try:
            await KnowledgeNetworkService.start_build_job(db, u1.id, n3_grammar.id)
            await KnowledgeNetworkService.build_deck_network(db, u1.id, n3_grammar.id, f"test_kn_{suffix}")
        finally:
            emb_service.encode_texts = orig_encode  # type: ignore[assignment]

        # Seed 8.5m, 5.5m, 3.5m study history
        await seed_user_study_history(
            db,
            u1,
            total_days=255,
            breaks_days_ago=[(236, 232), (195, 191), (148, 143), (96, 93), (48, 44)],
            single_skips_days_ago=[210, 120, 70, 22],
            daily_goal=60,
            reset_progress=True,
            seed_offset=11,
        )
        await seed_user_study_history(
            db,
            u2,
            total_days=165,
            breaks_days_ago=[(148, 145), (112, 108), (64, 61), (10, 9)],
            single_skips_days_ago=[130, 84, 34],
            daily_goal=35,
            reset_progress=True,
            seed_offset=22,
        )
        await seed_user_study_history(
            db,
            u3,
            total_days=105,
            breaks_days_ago=[(88, 85), (49, 46), (8, 6)],
            single_skips_days_ago=[70, 28],
            daily_goal=20,
            reset_progress=True,
            seed_offset=33,
        )

        # Audit all invariants
        summary = await verify_seeded_invariants(db, (u1_name, u2_name, u3_name))
        assert 240 <= summary[u1_name]["span_days"] <= 270
        assert 150 <= summary[u2_name]["span_days"] <= 180
        assert 90 <= summary[u3_name]["span_days"] <= 120
        assert summary[u1_name]["multi_day_breaks"] >= 4
        assert summary[u2_name]["multi_day_breaks"] >= 3
        assert summary[u3_name]["multi_day_breaks"] >= 2
        for uname in (u1_name, u2_name, u3_name):
            assert summary[uname]["min_studied_pct"] >= 30.0
            assert summary[uname]["streak_days"] >= 5

        # Verify no future revlogs and DailyDeckProgress exists across history
        now_future = datetime.utcnow() + timedelta(minutes=2)
        future_revs = (
            await db.execute(select(func.count(Revlog.id)).where(Revlog.user_id.in_([u1.id, u2.id, u3.id]), Revlog.created_at > now_future))
        ).scalar()
        assert future_revs == 0

        dp_count = (
            await db.execute(select(func.count(DailyDeckProgress.id)).where(DailyDeckProgress.user_id == u1.id))
        ).scalar()
        assert dp_count >= 50

        # Verify reset_progress=True is cleanly idempotent (does not duplicate revlogs)
        rev_before = summary[u2_name]["revlogs"]
        await seed_user_study_history(
            db,
            u2,
            total_days=165,
            breaks_days_ago=[(148, 145), (112, 108), (64, 61), (10, 9)],
            single_skips_days_ago=[130, 84, 34],
            daily_goal=35,
            reset_progress=True,
            seed_offset=22,
        )
        rev_after = (await db.execute(select(func.count(Revlog.id)).where(Revlog.user_id == u2.id))).scalar()
        assert rev_after == rev_before

    # ------------------------------------------------------------------
    # Exercise ALL important Backend APIs against the seeded accounts
    # ------------------------------------------------------------------
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        health = await client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["database"] == "ok"

        for uname, sched_expected in [(u1_name, "fsrs"), (u2_name, "sm2"), (u3_name, "fsrs")]:
            login_res = await client.post("/api/v1/auth/login", json={"username": uname, "password": DEFAULT_PW})
            assert login_res.status_code == 200
            token = login_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            me_res = await client.get("/api/v1/auth/me", headers=headers)
            assert me_res.status_code == 200
            assert me_res.json()["preferred_scheduler"] == sched_expected

            # 1) Overview stats
            ov_res = await client.get("/api/v1/stats/overview", headers=headers)
            assert ov_res.status_code == 200
            ov = ov_res.json()
            assert ov["user"]["streak_days"] >= 5
            assert ov["user"]["xp"] > 0
            assert ov["retention_rate"] is not None and 40.0 <= ov["retention_rate"] <= 100.0
            assert len(ov["daily_activity_14d"]) == 14
            assert ov["daily_activity_14d"][-1]["total"] > 0

            # 2) Deck tree
            decks_res = await client.get("/api/v1/decks", headers=headers)
            assert decks_res.status_code == 200
            tree = decks_res.json()
            assert len(tree) >= 1

            # Collect leaf deck ids from tree
            leaf_ids: list[int] = []

            def _walk(nodes):
                for n in nodes:
                    if n["children"]:
                        _walk(n["children"])
                    else:
                        leaf_ids.append(n["id"])

            _walk(tree)
            assert len(leaf_ids) >= 1

            # 3) Per-deck stats on every root/parent & leaf deck
            for node in tree:
                if node["children"]:
                    pds_res = await client.get(f"/api/v1/stats/deck/{node['id']}", headers=headers)
                    assert pds_res.status_code == 200
                    assert pds_res.json()["overview"]["progress_percent"] >= 30.0

            for did in leaf_ids:
                ds_res = await client.get(f"/api/v1/stats/deck/{did}", headers=headers)
                assert ds_res.status_code == 200
                ds = ds_res.json()
                assert ds["overview"]["progress_percent"] >= 30.0
                dist = ds["distribution"]
                assert dist["new"] >= 1
                assert dist["learning"] >= 1
                assert dist["relearning"] >= 1
                assert dist["review"] >= 1
                if ds["overview"]["total_cards"] >= 25:
                    tiers = ds["learned"]["tier_counts"]
                    assert all(tiers[t] >= 1 for t in ("tier1", "tier2", "tier3", "tier4", "tier5"))
                    assert (tiers["tier3"] + tiers["tier4"] + tiers["tier5"]) > (tiers["tier1"] + tiers["tier2"])

            # 4) Study queue & answer + lapsed_only + custom increase
            first_deck_id = leaf_ids[0]
            q_res = await client.get(f"/api/v1/study/queue?deck_id={first_deck_id}&filter_mode=all", headers=headers)
            assert q_res.status_code == 200
            q_data = q_res.json()
            assert q_data["card"] is not None
            ans_res = await client.post(
                "/api/v1/study/answer",
                headers=headers,
                json={"card_id": q_data["card"]["id"], "rating": 3, "time_taken_ms": 2100},
            )
            assert ans_res.status_code == 200

            weak_res = await client.get("/api/v1/study/queue?filter_mode=lapsed_only", headers=headers)
            assert weak_res.status_code == 200
            assert weak_res.json()["card"] is not None

            inc_res = await client.post(
                "/api/v1/study/custom-increase",
                headers=headers,
                json={"deck_id": first_deck_id, "amount": 5},
            )
            assert inc_res.status_code == 200
            assert inc_res.json()["success"] is True

            # 5) Card browser across states & card detail
            for st in ("all", "new", "learning", "lapsed"):
                br = await client.get(f"/api/v1/cards/browse?deck_id={first_deck_id}&state={st}&page=1&page_size=10", headers=headers)
                assert br.status_code == 200
                assert br.json()["total"] >= 1
                if st == "all":
                    cid0 = br.json()["items"][0]["id"]
                    cd_res = await client.get(f"/api/v1/cards/{cid0}", headers=headers)
                    assert cd_res.status_code == 200
                    assert "rendered" in cd_res.json()

            # 6) Quiz game lifecycle on a deck with >= 4 cards
            g_start = await client.post(
                "/api/v1/games/start",
                headers=headers,
                json={"deck_id": first_deck_id, "total_questions": 4, "srs_sync": True},
            )
            assert g_start.status_code == 200
            g_data = g_start.json()
            sid = g_data["session_id"]
            q0 = g_data["questions"][0]
            g_ans = await client.post(
                "/api/v1/games/answer",
                headers=headers,
                json={"session_id": sid, "card_id": q0["card_id"], "selected_key": "A", "response_time_ms": 1800},
            )
            assert g_ans.status_code == 200
            g_fin = await client.post("/api/v1/games/finish", headers=headers, json={"session_id": sid})
            assert g_fin.status_code == 200
            g_get = await client.get(f"/api/v1/games/{sid}", headers=headers)
            assert g_get.status_code == 200

            # 7) Knowledge Network endpoints for u1
            if uname == u1_name:
                kn_list = await client.get("/api/v1/knowledge-network/built-decks", headers=headers)
                assert kn_list.status_code == 200
                assert len(kn_list.json()["deck_ids"]) >= 1
                kn_did = kn_list.json()["deck_ids"][0]
                kn_graph = await client.get(f"/api/v1/knowledge-network/decks/{kn_did}/graph", headers=headers)
                assert kn_graph.status_code == 200
                nodes = kn_graph.json()["nodes"]
                levels = {nd["mastery_level"] for nd in nodes}
                assert {"new", "learning", "weak", "strong", "mastered"}.issubset(levels)
                kn_ana = await client.get(f"/api/v1/knowledge-network/decks/{kn_did}/analysis", headers=headers)
                assert kn_ana.status_code == 200
                kn_el = await client.get(f"/api/v1/knowledge-network/decks/{kn_did}/eligibility", headers=headers)
                assert kn_el.status_code == 200
                kn_study = await client.get(
                    f"/api/v1/study/queue?deck_id={kn_did}&mode=knowledge&filter_mode=new_only",
                    headers=headers,
                )
                assert kn_study.status_code == 200
                assert kn_study.json()["card"] is not None

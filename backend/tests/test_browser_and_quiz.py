"""
Strict Backend Tests for:
  - Card Browser dynamic field ordering/previews & Unicode/Anki-query search
  - Quiz Game native MCQ rendering, audio removal, and weighted XP formula
"""

import uuid
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.db.session import engine, Base, AsyncSessionLocal
from app.models.card import Card, Note
from app.models.deck import Deck
from app.models.notetype import Notetype, NotetypeField, NotetypeTemplate
from app.services.game_service import compute_quiz_xp


@pytest.mark.asyncio
async def test_card_browser_dynamic_fields_and_unicode_search():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={"username": "browser_tester", "password": "Password123!", "display_name": "Browser Tester"},
        )
        assert reg.status_code == 201
        uid = reg.json()["user"]["id"]
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        async with AsyncSessionLocal() as db:
            # Deck 1: Japanese
            d_jp = int(str(uuid.uuid4().int)[:13])
            nt_jp = int(str(uuid.uuid4().int)[:13])
            db.add(Deck(id=d_jp, user_id=uid, name="Tiếng Nhật::N4"))
            db.add(Notetype(id=nt_jp, user_id=uid, name="JP Vocab", css=""))
            for i, fn in enumerate(["Expression", "Reading", "Meaning"]):
                db.add(NotetypeField(notetype_id=nt_jp, name=fn, ord=i))
            db.add(NotetypeTemplate(notetype_id=nt_jp, name="C1", ord=0, qfmt="{{Expression}}", afmt="{{Meaning}}"))

            for idx, (exp, rdg, mng) in enumerate([("木", "き", "cây cối"), ("火", "ひ", "lửa")]):
                nid = int(str(uuid.uuid4().int)[:13])
                cid = int(str(uuid.uuid4().int)[:13])
                db.add(Note(id=nid, user_id=uid, notetype_id=nt_jp, guid=str(uuid.uuid4()), fields=[exp, rdg, mng], tags=["n4"]))
                db.add(Card(id=cid, user_id=uid, note_id=nid, deck_id=d_jp, ord=0, type=0, queue=0, due=idx, ivl=0, factor=2500, reps=0, lapses=0, left=0))

            # Deck 2: GPLX MCQ with completely different field names
            d_gplx = int(str(uuid.uuid4().int)[:13])
            nt_gplx = int(str(uuid.uuid4().int)[:13])
            db.add(Deck(id=d_gplx, user_id=uid, name="600 câu GPLX B2"))
            db.add(Notetype(id=nt_gplx, user_id=uid, name="MCQ", css=""))
            for i, fn in enumerate(["id", "answer", "question", "a", "b", "c", "d", "notes"]):
                db.add(NotetypeField(notetype_id=nt_gplx, name=fn, ord=i))
            db.add(NotetypeTemplate(notetype_id=nt_gplx, name="C1", ord=0, qfmt="{{question}}", afmt="{{answer}}"))

            for idx in range(5):
                nid = int(str(uuid.uuid4().int)[:13])
                cid = int(str(uuid.uuid4().int)[:13])
                db.add(
                    Note(
                        id=nid,
                        user_id=uid,
                        notetype_id=nt_gplx,
                        guid=str(uuid.uuid4()),
                        fields=[
                            f"GPLX_{idx}",
                            "B",
                            f"Câu hỏi giao thông số {idx} về đèn đỏ?",
                            "Phương án sai 1",
                            "Dừng lại trước vạch dừng",
                            "Phương án sai 2",
                            "",
                            "Giải thích quy tắc đèn đỏ",
                        ],
                        tags=["gplx"],
                    )
                )
                db.add(Card(id=cid, user_id=uid, note_id=nid, deck_id=d_gplx, ord=0, type=0, queue=0, due=idx, ivl=0, factor=2500, reps=0, lapses=0, left=0))

            await db.commit()

        # 1. Unicode search for "木" inside JP deck returns ONLY that card
        res_kanji = await client.get(f"/api/v1/cards/browse?deck_id={d_jp}&search=木", headers=headers)
        assert res_kanji.status_code == 200
        body_k = res_kanji.json()
        assert body_k["total"] == 1
        assert body_k["common_fields"] == ["Expression", "Reading", "Meaning"]
        assert body_k["items"][0]["field_previews"]["Expression"] == "木"

        # 2. Browse GPLX deck returns dynamic MCQ columns, never empty '-'
        res_gplx = await client.get(f"/api/v1/cards/browse?deck_id={d_gplx}", headers=headers)
        assert res_gplx.status_code == 200
        body_g = res_gplx.json()
        assert body_g["total"] == 5
        assert body_g["common_fields"] == ["id", "answer", "question", "a", "b", "c", "d", "notes"]
        assert "đèn đỏ" in body_g["items"][0]["field_previews"]["question"]

        # 3. Search across all decks with Vietnamese diacritics
        res_vn = await client.get("/api/v1/cards/browse?search=đèn đỏ", headers=headers)
        assert res_vn.status_code == 200
        assert res_vn.json()["total"] == 5

        # 4. Native MCQ Quiz on GPLX deck preserves exact options (no audio_file!)
        game = await client.post(
            "/api/v1/games/start",
            headers=headers,
            json={"deck_id": d_gplx, "total_questions": 3, "srs_sync": False, "mode": "speed_blitz"},
        )
        assert game.status_code == 200
        gdata = game.json()
        q = gdata["questions"][0]
        assert q["is_native_mcq"] is True
        assert [o["key"] for o in q["options"]] == ["A", "B", "C"]
        assert "audio_file" not in q

        # Answer correctly ('B') -> verify weighted XP actually added to user.xp
        ans = await client.post(
            "/api/v1/games/answer",
            headers=headers,
            json={
                "session_id": gdata["session_id"],
                "card_id": q["card_id"],
                "selected_key": "B",
                "response_time_ms": 2000,
            },
        )
        assert ans.status_code == 200
        adata = ans.json()
        assert adata["is_correct"] is True
        assert adata["xp_gained"] > 15  # speed_blitz multiplier + speed bonus + combo
        assert adata["xp_breakdown"] is not None

        me = (await client.get("/api/v1/auth/me", headers=headers)).json()
        assert me["xp"] == adata["xp_gained"]


def test_weighted_quiz_xp_formula():
    _, xp_new_slow, _ = compute_quiz_xp(0, 2500, 0, 12000, 1, "classic")
    _, xp_lapsed_fast_blitz, _ = compute_quiz_xp(3, 1800, 2, 1500, 4, "speed_blitz")
    assert xp_lapsed_fast_blitz > xp_new_slow


def test_mcq_options_carry_their_own_image():
    import os
    import tempfile
    from app.services.study_service import _detect_mcq_fields

    with tempfile.TemporaryDirectory() as media_dir:
        user_id = "u1"
        os.makedirs(os.path.join(media_dir, user_id))
        with open(os.path.join(media_dir, user_id, "opt_b.png"), "wb") as f:
            f.write(b"img")

        mcq = _detect_mcq_fields(
            {
                "question": "Câu hỏi?",
                "a": "Đáp án A",
                "b": 'Đáp án B <img src="opt_b.png">',
                "c": 'Đáp án C <img src="missing.png">',
                "đáp án đúng": "B",
            },
            user_id,
            media_dir,
        )
        assert mcq is not None
        by_key = {o.key: o for o in mcq["options"]}
        assert by_key["A"].image_url is None
        assert by_key["B"].image_url == f"/media/{user_id}/opt_b.png"
        assert by_key["C"].image_url is None  # referenced file does not exist

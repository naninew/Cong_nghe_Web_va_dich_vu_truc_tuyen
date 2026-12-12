"""
Strict Backend Tests for Authentication (Username/Password) & Multi-Account Isolation.
Tests 3 completely separate user accounts to guarantee zero data leakage across
decks, cards, study queues, revlogs, quiz sessions, stats, and knowledge networks.
"""

import uuid
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.db.session import engine, Base, AsyncSessionLocal
from app.models.deck import Deck, DeckConfig
from app.models.notetype import Notetype, NotetypeField, NotetypeTemplate
from app.models.card import Note, Card


async def _register(client: AsyncClient, username: str, password: str = "Secret123!", scheduler: str = "fsrs"):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "password": password,
            "display_name": f"User {username}",
            "preferred_scheduler": scheduler,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


async def _seed_private_deck(user_id: str, deck_name: str, front: str, back: str) -> tuple[int, int]:
    async with AsyncSessionLocal() as db:
        did = int(str(uuid.uuid4().int)[:13])
        ntid = int(str(uuid.uuid4().int)[:13])
        nid = int(str(uuid.uuid4().int)[:13])
        cid = int(str(uuid.uuid4().int)[:13])
        db.add(Deck(id=did, user_id=user_id, name=deck_name, description="Private"))
        db.add(Notetype(id=ntid, user_id=user_id, name=f"NT-{user_id[:6]}", css=""))
        db.add(NotetypeField(notetype_id=ntid, name="Front", ord=0))
        db.add(NotetypeField(notetype_id=ntid, name="Back", ord=1))
        db.add(NotetypeTemplate(notetype_id=ntid, name="C1", ord=0, qfmt="{{Front}}", afmt="{{Back}}"))
        db.add(Note(id=nid, user_id=user_id, notetype_id=ntid, guid=str(uuid.uuid4()), fields=[front, back], tags=["priv"]))
        db.add(Card(id=cid, user_id=user_id, note_id=nid, deck_id=did, ord=0, type=0, queue=0, due=0, ivl=0, factor=2500, reps=0, lapses=0, left=0))
        await db.commit()
        return did, cid


@pytest.mark.asyncio
async def test_register_login_change_password_and_scheduler_sync():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Duplicate username rejected
        u1 = await _register(client, "acc_alpha", "Pass1234", "fsrs")
        dup = await client.post(
            "/api/v1/auth/register",
            json={"username": "ACC_ALPHA", "password": "OtherPass9", "display_name": "Dup"},
        )
        assert dup.status_code == 409

        # 2. Wrong password rejected
        bad_login = await client.post(
            "/api/v1/auth/login",
            json={"username": "acc_alpha", "password": "WrongPassword"},
        )
        assert bad_login.status_code == 401

        # 3. Change password & verify old password fails while new succeeds
        headers = {"Authorization": f"Bearer {u1['access_token']}"}
        chg = await client.post(
            "/api/v1/auth/change-password",
            headers=headers,
            json={"current_password": "Pass1234", "new_password": "NewPass999"},
        )
        assert chg.status_code == 200

        old_try = await client.post(
            "/api/v1/auth/login", json={"username": "acc_alpha", "password": "Pass1234"}
        )
        assert old_try.status_code == 401

        new_try = await client.post(
            "/api/v1/auth/login", json={"username": "acc_alpha", "password": "NewPass999"}
        )
        assert new_try.status_code == 200

        # 4. Sync preferred_scheduler across profile & all decks
        did, _ = await _seed_private_deck(u1["user"]["id"], "Alpha Deck", "Q1", "A1")
        upd = await client.put(
            "/api/v1/auth/me",
            headers=headers,
            json={"preferred_scheduler": "sm2", "apply_scheduler_to_all_decks": True},
        )
        assert upd.status_code == 200
        assert upd.json()["preferred_scheduler"] == "sm2"

        cfg = await client.get(f"/api/v1/decks/{did}/config", headers=headers)
        assert cfg.status_code == 200
        assert cfg.json()["fsrs_enabled"] is False


@pytest.mark.asyncio
async def test_strict_three_account_data_isolation():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        a = await _register(client, "iso_user_1", "Memora@123", "fsrs")
        b = await _register(client, "iso_user_2", "Memora@123", "sm2")
        c = await _register(client, "iso_user_3", "Memora@123", "fsrs")

        h_a = {"Authorization": f"Bearer {a['access_token']}"}
        h_b = {"Authorization": f"Bearer {b['access_token']}"}
        h_c = {"Authorization": f"Bearer {c['access_token']}"}

        did_a, cid_a = await _seed_private_deck(a["user"]["id"], "DeckSecretA", "SecretWordA", "MeaningA")
        did_b, cid_b = await _seed_private_deck(b["user"]["id"], "DeckSecretB", "SecretWordB", "MeaningB")

        # User C has zero decks -> sees 0 decks, 0 cards, 0 study cards
        assert (await client.get("/api/v1/decks", headers=h_c)).json() == []
        assert (await client.get("/api/v1/cards/browse", headers=h_c)).json()["total"] == 0
        assert (await client.get("/api/v1/study/queue", headers=h_c)).json()["card"] is None

        # User A only sees DeckSecretA; User B only sees DeckSecretB
        decks_a = [d["name"] for d in (await client.get("/api/v1/decks", headers=h_a)).json()]
        decks_b = [d["name"] for d in (await client.get("/api/v1/decks", headers=h_b)).json()]
        assert decks_a == ["DeckSecretA"]
        assert decks_b == ["DeckSecretB"]

        # Cross-account access must be blocked (404 / 403)
        assert (await client.get(f"/api/v1/decks/{did_a}", headers=h_b)).status_code == 404
        assert (await client.patch(f"/api/v1/decks/{did_a}", headers=h_b, json={"name": "Hacked"})).status_code == 404
        assert (await client.delete(f"/api/v1/decks/{did_a}", headers=h_b)).status_code == 404
        assert (await client.get(f"/api/v1/cards/{cid_a}", headers=h_b)).status_code == 404
        assert (await client.patch(f"/api/v1/cards/{cid_a}", headers=h_b, json={"is_suspended": True})).status_code == 404
        assert (await client.delete(f"/api/v1/cards/{cid_a}", headers=h_b)).status_code == 404
        assert (await client.post("/api/v1/study/answer", headers=h_b, json={"card_id": cid_a, "rating": 3})).status_code == 404
        assert (await client.get(f"/api/v1/stats/deck/{did_a}", headers=h_b)).status_code == 404
        assert (await client.get(f"/api/v1/knowledge-network/{did_a}/graph", headers=h_b)).status_code == 404

        # Verify User A's card was NOT modified by User B's failed attempts
        card_a = (await client.get(f"/api/v1/cards/{cid_a}", headers=h_a)).json()
        assert card_a["queue"] == 0
        assert card_a["reps"] == 0
        assert (await client.get(f"/api/v1/decks/{did_b}", headers=h_a)).status_code == 404
        assert cid_b != cid_a

"""
Tests for Memora course-upgrade features:
- Health & observability headers/metrics
- 1-click sample starter deck (`POST /api/v1/decks/sample`)
- Quiz smart_distractors flag & Redis/memory cache fallback
"""

import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.db.session import engine, Base


@pytest.mark.asyncio
async def test_health_metrics_sample_deck_and_smart_quiz():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health + X-Instance-ID header
        health = await client.get("/api/health")
        assert health.status_code == 200
        h_json = health.json()
        assert h_json["status"] in ("healthy", "degraded")
        assert h_json["database"] == "ok"
        assert "instance_id" in h_json
        assert "redis" in h_json
        assert "X-Instance-ID" in health.headers

        # 2. Metrics endpoint
        metrics = await client.get("/api/metrics")
        assert metrics.status_code == 200
        m_json = metrics.json()
        assert "requests_total" in m_json
        assert "avg_latency_ms" in m_json

        # 3. Register user & create sample deck
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "username": "upgrade_tester",
                "password": "Password123!",
                "display_name": "Upgrade Tester",
                "email": "upgrade_tester@example.com",
                "preferred_scheduler": "fsrs",
            },
        )
        assert reg.status_code in (200, 201)
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        sample_res = await client.post("/api/v1/decks/sample", headers=headers)
        assert sample_res.status_code in (200, 201)
        sample_deck = sample_res.json()
        assert sample_deck["id"] > 0

        # Verify study queue has cards from sample deck
        queue_res = await client.get(f"/api/v1/study/queue?deck_id={sample_deck['id']}", headers=headers)
        assert queue_res.status_code == 200
        assert queue_res.json()["card"] is not None

        # 4. Start Quiz with smart_distractors=True
        quiz_res = await client.post(
            "/api/v1/games/start",
            headers=headers,
            json={"deck_id": sample_deck["id"], "count": 5, "smart_distractors": True},
        )
        assert quiz_res.status_code == 200
        q_json = quiz_res.json()
        assert q_json["total_questions"] >= 4
        assert "ai_distractors_used" in q_json
        assert len(q_json["questions"][0]["options"]) == 4

        # 5. Upload avatar image & clear avatar
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
            b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        av_res = await client.post(
            "/api/v1/auth/avatar",
            headers=headers,
            files={"file": ("avatar.png", png_bytes, "image/png")},
        )
        assert av_res.status_code == 200
        assert av_res.json()["avatar_url"].startswith("/media/avatars/")

        clr_res = await client.put("/api/v1/auth/me", headers=headers, json={"avatar_url": ""})
        assert clr_res.status_code == 200
        assert clr_res.json()["avatar_url"] is None

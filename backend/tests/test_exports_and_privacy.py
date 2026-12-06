from datetime import datetime, timedelta, timezone

from app.services.exports import export_participants_csv, sanitize_csv_cell
from app.services.privacy import purge_expired_personality_responses
from tests.conftest import auth_headers


def test_csv_formula_injection_protection():
    assert sanitize_csv_cell("=CMD('calc')") == "'=CMD('calc')"
    assert sanitize_csv_cell("+SUM(A1:A2)") == "'+SUM(A1:A2)"
    assert sanitize_csv_cell("-1+1") == "'-1+1"
    assert sanitize_csv_cell("@evil") == "'@evil"
    assert sanitize_csv_cell("  =HYPERLINK()") == "'  =HYPERLINK()"
    assert sanitize_csv_cell("Normal Name") == "Normal Name"

    csv_out = export_participants_csv(
        [
            {
                "participant_code": "AIE001",
                "full_name": "=1+1",
                "preferred_name": "Safe",
                "email": "safe@example.test",
                "organisation": "@Org",
                "preferred_languages": ["English"],
                "status": "checked_in",
                "checked_in": True,
                "consent_personality_profiling": True,
                "consent_share_interests": True,
                "interests": ["Music"],
                "archetype": "The Connector",
            }
        ]
    )
    assert "'=1+1" in csv_out
    assert "'@Org" in csv_out


def test_30_day_retention_purge_and_self_deletion(client, test_repo):
    h = auth_headers("u-ret", "ret@example.com")
    client.post(
        "/api/participants/register",
        headers=h,
        json={
            "full_name": "Retention User",
            "preferred_name": "Ret",
            "email": "ret@example.com",
            "is_18_plus": True,
            "preferred_languages": ["English"],
            "code_of_conduct_accepted": True,
            "consent_personality_profiling": True,
            "consent_share_interests": True,
        },
    )
    client.post("/api/assessments/personality", headers=h, json={f"q{i}": 4 for i in range(1, 13)})

    event = test_repo.get_active_event("beyond-the-bio")
    p = test_repo.get_participant_by_user(event["id"], "u-ret")
    assert test_repo.get_personality_responses(p["id"])["q1"] == 4

    # Purge 31 days in the future -> raw answers cleared, profile retained
    future = (datetime.now(timezone.utc) + timedelta(days=31)).isoformat()
    purged = purge_expired_personality_responses(test_repo, now_iso=future)
    assert purged == 1
    raw_after = test_repo.get_personality_responses(p["id"])
    assert raw_after["q1"] is None
    assert raw_after["purged_at"] is not None
    assert test_repo.get_personality_profile(p["id"]) is not None

    # Self-deletion removes all participant records
    del_resp = client.delete("/api/participants/me", headers=h)
    assert del_resp.status_code == 200
    assert test_repo.get_participant_by_user(event["id"], "u-ret") is None

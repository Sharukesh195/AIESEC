from tests.conftest import auth_headers
from tests.test_api_security import _register_and_complete


def test_36_guests_seated_at_9_tables_before_check_in_with_companions_apart(client, test_repo):
    # Guest 0 says they are coming with guest 1 (email typed in a different case)
    for i in range(36):
        _register_and_complete(
            client,
            f"guest-{i}",
            f"guest{i}@example.com",
            f"Guest{i}",
            consent_prof=(i % 2 == 0),
            companions=["GUEST1@example.com"] if i == 0 else None,
        )

    admin_uid = "organiser-1"
    test_repo.set_user_role(admin_uid, "organiser")
    h = auth_headers(admin_uid, "org@example.com")

    rounds = client.get("/api/admin/rounds", headers=h).json()
    assert [(r["name"], r["round_type"], r["table_capacity"]) for r in rounds] == [("Dinner Tables", "circle", 4)]

    res = client.post(f"/api/admin/rounds/{rounds[0]['id']}/generate", headers=h, json={})
    assert res.status_code == 200, res.text
    body = res.json()
    tables = [[m["id"] if isinstance(m, dict) else m for m in match["members"]] for match in body["matches"]]
    assert [len(t) for t in tables] == [4] * 9
    assert body["unmatched"] == []

    by_email = {p["email"]: p["id"] for p in test_repo.list_participants(rounds[0]["event_id"])}
    g0, g1 = by_email["guest0@example.com"], by_email["guest1@example.com"]
    stored = {p["id"]: p for p in test_repo.list_participants(rounds[0]["event_id"])}
    assert stored[g0]["companion_emails"] == ["guest1@example.com"]
    assert not any(g0 in t and g1 in t for t in tables)

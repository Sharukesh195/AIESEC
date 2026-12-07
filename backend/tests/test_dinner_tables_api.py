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


def _dinner_round(client, test_repo, n):
    ids = [_register_and_complete(client, f"g-{i}", f"g{i}@example.com", f"G{i}")["id"] for i in range(n)]
    test_repo.set_user_role("organiser-1", "organiser")
    h = auth_headers("organiser-1", "org@example.com")
    rnd = client.get("/api/admin/rounds", headers=h).json()[0]
    res = client.post(f"/api/admin/rounds/{rnd['id']}/generate", headers=h, json={})
    assert res.status_code == 200, res.text
    return ids, h, rnd["id"], res.json()["matches"]


def test_guests_only_see_their_table_after_check_in(client, test_repo):
    ids, h, round_id, _ = _dinner_round(client, test_repo, 4)
    assert client.post(f"/api/admin/rounds/{round_id}/publish", headers=h).status_code == 200

    guest = auth_headers("g-0", "g0@example.com")
    before = client.get("/api/matches/current", headers=guest).json()
    assert before["matches"] == [] and "check in" in before["status_message"].lower()

    client.patch(f"/api/admin/participants/{ids[0]}", headers=h, json={"checked_in": True})
    after = client.get("/api/matches/current", headers=guest).json()
    assert len(after["matches"]) == 1 and len(after["matches"][0]["partners"]) == 3


def test_lock_and_publish_refuse_a_table_that_breaks_a_rule_added_later(client, test_repo):
    ids, h, round_id, matches = _dinner_round(client, test_repo, 4)
    a, b = [m["id"] for m in matches[0]["members"]][:2]
    created = client.post("/api/admin/exclusions", headers=h, json={"participant_a_id": a, "participant_b_id": b})
    assert created.status_code == 201, created.text

    for action in ("lock", "publish"):
        res = client.post(f"/api/admin/rounds/{round_id}/{action}", headers=h)
        assert res.status_code == 409 and "do-not-pair" in res.json()["detail"]


def test_deleting_a_guest_removes_their_email_from_companion_lists(client, test_repo):
    _register_and_complete(client, "g-0", "g0@example.com", "G0", companions=["g1@example.com", "g2@example.com"])
    _register_and_complete(client, "g-1", "g1@example.com", "G1")
    assert client.delete("/api/participants/me", headers=auth_headers("g-1", "g1@example.com")).status_code in (200, 204)

    event_id = client.get("/api/admin/rounds", headers=_organiser(test_repo)).json()[0]["event_id"]
    g0 = next(p for p in test_repo.list_participants(event_id) if p["email"] == "g0@example.com")
    assert g0["companion_emails"] == ["g2@example.com"]


def _organiser(test_repo):
    test_repo.set_user_role("organiser-1", "organiser")
    return auth_headers("organiser-1", "org@example.com")


def test_generate_warns_about_companion_emails_that_match_no_guest(client, test_repo):
    _register_and_complete(client, "g-0", "g0@example.com", "G0", companions=["nobody@example.com"])
    for i in range(1, 4):
        _register_and_complete(client, f"g-{i}", f"g{i}@example.com", f"G{i}")
    h = _organiser(test_repo)
    rnd = client.get("/api/admin/rounds", headers=h).json()[0]
    warnings = client.post(f"/api/admin/rounds/{rnd['id']}/generate", headers=h, json={}).json()["warnings"]
    assert any("nobody@example.com" in w and "no guest registered" in w for w in warnings)


def test_guests_can_update_their_companion_emails(client, test_repo):
    _register_and_complete(client, "g-0", "g0@example.com", "G0")
    guest = auth_headers("g-0", "g0@example.com")
    res = client.patch("/api/participants/me", headers=guest, json={"companion_emails": [" Friend@Example.com", "g0@example.com"]})
    assert res.status_code == 200, res.text
    event_id = client.get("/api/admin/rounds", headers=_organiser(test_repo)).json()[0]["event_id"]
    me = next(p for p in test_repo.list_participants(event_id) if p["email"] == "g0@example.com")
    assert me["companion_emails"] == ["friend@example.com"]

    too_many = [f"f{i}@example.com" for i in range(6)]
    assert client.patch("/api/participants/me", headers=guest, json={"companion_emails": too_many}).status_code == 422

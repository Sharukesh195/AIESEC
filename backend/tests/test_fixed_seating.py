import importlib.util
import random
import statistics
from itertools import combinations
from pathlib import Path

import pytest

from app.services.compatibility import MatchableParticipant, compute_pair_compatibility
from app.services.matcher import canonical_pair
from app.services.seating import (
    companion_exclusions,
    generate_fixed_tables,
    is_talkative,
    table_sizes,
    topic_similarity,
)

W = {"interests": 35, "conversation": 30, "personality": 20, "goals": 15}
INTS = ["music", "travel", "books", "films", "tech", "sports", "food", "art", "gaming", "fitness", "startups", "photo"]


def make(i, r, e=None, checked_in=False, langs=("English",), topic=None):
    ints = r.sample(INTS, 3)
    e_val = e if e is not None else round(r.uniform(1, 5), 2)
    return MatchableParticipant(
        id=f"id{i:03}", participant_code=f"AIE{i:03}", preferred_name=f"G{i}", languages=set(langs),
        interests=ints, interest_slugs=set(ints), consent_share_interests=True, has_personality=True,
        extraversion_raw=e_val, agreeableness_raw=round(r.uniform(1, 5), 2), intellect_raw=round(r.uniform(1, 5), 2),
        conversation_depth=r.choice(["deep", "lighthearted", "mix"]),
        initiation_style=r.choice(["initiate", "prefer_other", "depends"]),
        conversation_pace=r.choice(["slow", "fast", "either"]),
        partner_preference=r.choice(["similar", "different", "open"]),
        event_goal=r.choice(["new_friendships", "professional_networking", "new_perspectives", "comfort_zone", "having_fun"]),
        different_energy_openness=r.choice(["yes", "prefer_similar", "no_preference"]),
        talk_for_hours_topic=topic, checked_in=checked_in, status="assessed",
    )


def guests(n, seed=0, n_talkative=None):
    r = random.Random(seed)
    out = []
    for i in range(n):
        e = None
        if n_talkative is not None:
            e = 4.5 if i < n_talkative else 2.0
        out.append(make(i, r, e=e))
    return out


def members(result):
    return [m["member_ids"] for m in result["matches"]]


def test_table_sizes():
    assert table_sizes(36) == [4] * 9
    assert sorted(table_sizes(37)) == [4] * 8 + [5]
    assert sorted(table_sizes(34)) == [3, 3] + [4] * 7
    assert sorted(table_sizes(35)) == [3] + [4] * 8
    assert table_sizes(3) == [3]
    assert table_sizes(0) == []


def test_36_guests_make_9_tables_of_4_without_check_in():
    res = generate_fixed_tables(guests(36), set(), W, table_size=4)
    tables = members(res)
    assert [len(t) for t in tables] == [4] * 9
    assert sorted(pid for t in tables for pid in t) == sorted(f"id{i:03}" for i in range(36))
    assert res["unmatched"] == []


def test_require_check_in_filters_guests():
    ps = guests(8)
    res = generate_fixed_tables(ps, set(), W, table_size=4, require_check_in=True)
    assert res["eligible_count"] == 0 and res["matches"] == []


def test_excluded_pairs_never_share_a_table():
    ps = guests(36, seed=3)
    excl = {canonical_pair("id000", "id001"), canonical_pair("id002", "id003"), canonical_pair("id002", "id004")}
    for t in members(generate_fixed_tables(ps, excl, W)):
        for a, b in combinations(t, 2):
            assert canonical_pair(a, b) not in excl


def test_every_table_has_a_talkative_guest_but_not_all():
    ps = guests(36, seed=5, n_talkative=12)
    by = {p.id: p for p in ps}
    for t in members(generate_fixed_tables(ps, set(), W)):
        flags = [is_talkative(by[x]) for x in t]
        assert any(flags) and not all(flags)


def test_warns_when_too_few_talkative():
    res = generate_fixed_tables(guests(36, seed=5, n_talkative=4), set(), W)
    assert any("talkative" in w for w in res["warnings"])
    assert sum(len(t) for t in members(res)) == 36


def test_deterministic():
    ps = guests(36, seed=9)
    assert members(generate_fixed_tables(ps, set(), W)) == members(generate_fixed_tables(ps, set(), W))


def test_worst_table_beats_greedy_circles():
    from app.services.matcher import generate_connection_circles

    worst_new, worst_old = [], []
    for seed in range(5):
        ps = [p for p in guests(36, seed=seed)]
        ps_in = [p.__class__(**{**p.__dict__, "checked_in": True}) for p in ps]
        S = {frozenset((a.id, b.id)): compute_pair_compatibility(a, b, W)["total_score"] for a, b in combinations(ps, 2)}
        mean = lambda t: statistics.mean(S[frozenset(x)] for x in combinations(t, 2))
        worst_new.append(min(mean(t) for t in members(generate_fixed_tables(ps, set(), W))))
        worst_old.append(min(mean(t) for t in members(generate_connection_circles(ps_in, set(), set(), W, target_size=4))))
    assert statistics.mean(worst_new) > statistics.mean(worst_old)


def test_language_mismatch_is_reported_not_crashing():
    r = random.Random(1)
    ps = guests(8) + [make(99, r, langs=("Esperanto",))]
    res = generate_fixed_tables(ps, set(), W)
    for t in members(res):
        assert "id099" not in t or len(t) == 1
    assert "id099" in {u["id"] for u in res["unmatched"]}


def test_topic_similarity():
    assert topic_similarity("Formula 1 racing strategy", "formula 1 racing") > 0.5
    assert topic_similarity("", "anything") == 0.0
    assert topic_similarity("the and of", "the and of") == 0.0


def test_companion_exclusions_by_email():
    rows = [
        {"id": "a", "email": "A@x.com", "companion_emails": ["b@x.com"], "status": "assessed"},
        {"id": "b", "email": "b@x.com", "companion_emails": [], "status": "assessed"},
        {"id": "c", "email": "c@x.com", "companion_emails": ["nobody@x.com", "C@x.com"], "status": "assessed"},
    ]
    assert companion_exclusions(rows) == {canonical_pair("a", "b")}


def test_scarce_talkative_guests_are_spread_one_per_table():
    ps = guests(36, seed=5, n_talkative=7)
    by = {p.id: p for p in ps}
    tables = members(generate_fixed_tables(ps, set(), W))
    counts = [sum(is_talkative(by[x]) for x in t) for t in tables]
    assert counts.count(0) == 2 and max(counts) == 1


def _clashes(res, ps, excluded=frozenset()):
    by = {p.id: p for p in ps}
    return [
        (a, b)
        for t in members(res)
        for a, b in combinations(t, 2)
        if not (by[a].languages & by[b].languages) or canonical_pair(a, b) in excluded
    ]


def test_guests_without_a_common_language_are_left_unseated_not_seated_with_strangers():
    r = random.Random(1)
    ps = [make(i, r, langs=("French",) if i < 2 else ("English",)) for i in range(36)]
    res = generate_fixed_tables(ps, set(), W)
    assert _clashes(res, ps) == []
    seated = {pid for t in members(res) for pid in t}
    unseated = {u["id"] for u in res["unmatched"]}
    assert seated | unseated == {p.id for p in ps} and not seated & unseated
    assert all(len(t) >= 3 for t in members(res))
    assert any("could not be seated" in w for w in res["warnings"])


def test_do_not_pair_is_never_broken_even_when_unavoidable():
    r = random.Random(1)
    ps = [make(i, r) for i in range(4)]
    excl = {canonical_pair("id000", "id001")}
    res = generate_fixed_tables(ps, excl, W)
    assert _clashes(res, ps, excl) == []
    assert len(res["unmatched"]) == 1 and res["unmatched"][0]["id"] in ("id000", "id001")


@pytest.mark.parametrize("size", [3, 4, 5, 6, 7, 8])
def test_table_sizes_never_leave_a_table_of_1_or_2(size):
    for n in range(3, 80):
        sizes = table_sizes(n, size)
        assert sum(sizes) == n and min(sizes) >= 3, (n, size, sizes)
    assert table_sizes(7, 5) == [4, 3] and table_sizes(8, 6) == [4, 4]


def test_unknown_companion_emails_are_reported():
    from app.services.seating import unknown_companion_emails

    rows = [
        {"id": "a", "participant_code": "AIE001", "email": "a@x.com", "companion_emails": ["b@x.com", "Typo@x.com "], "status": "assessed"},
        {"id": "b", "participant_code": "AIE002", "email": "b@x.com", "companion_emails": [], "status": "assessed"},
    ]
    assert unknown_companion_emails(rows) == [("AIE001", "typo@x.com")]


def test_only_circle_or_4_plus_rounds_use_fixed_tables():
    from app.routers.admin import _uses_fixed_tables

    assert _uses_fixed_tables({"round_type": "circle", "table_capacity": 4})
    assert _uses_fixed_tables({"round_type": "comfort", "table_capacity": 4})
    assert not _uses_fixed_tables({"round_type": "comfort", "table_capacity": 3})
    assert not _uses_fixed_tables({"round_type": "unexpected", "table_capacity": 2})


def test_old_local_database_is_upgraded_to_one_dinner_round(tmp_path):
    from app.db import SqliteRepository

    path = str(tmp_path / "old.sqlite3")
    repo = SqliteRepository(path)
    c = repo._conn
    ev = c.execute("SELECT id FROM events").fetchone()[0]
    c.execute("UPDATE events SET capacity = 60 WHERE id = ?", (ev,))
    c.execute("UPDATE event_rounds SET name = 'The Connection Circle', round_number = 3 WHERE event_id = ?", (ev,))
    for num, rtype in ((1, "comfort"), (2, "unexpected")):
        c.execute(
            "INSERT INTO event_rounds (id, event_id, round_number, name, round_type, table_capacity, duration_minutes,"
            " allow_repeat_matches, weights, status, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, 2, 20, 0, '{}', 'draft', 'x', 'x')",
            (f"r{num}", ev, num, f"Old {rtype}", rtype),
        )
    c.commit()
    c.close()

    upgraded = SqliteRepository(path)
    rounds = upgraded.list_rounds(ev)
    assert [(r["round_number"], r["name"], r["table_capacity"]) for r in rounds] == [(1, "Dinner Tables", 4)]
    assert upgraded.get_active_event("beyond-the-bio")["capacity"] == 36

import importlib.util
from pathlib import Path

from app.services.matcher import (
    canonical_pair,
    generate_connection_circles,
    generate_pairwise_matching,
)
from app.services.participant_builder import load_matchable_participants

_SEED_PATH = Path(__file__).resolve().parents[2] / "supabase" / "seed_synthetic_60.py"
_SPEC = importlib.util.spec_from_file_location("seed_synthetic_60", _SEED_PATH)
_SEED_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_SEED_MOD)
seed_60_participants = _SEED_MOD.seed_60_participants

DEFAULT_WEIGHTS = {"interests": 35, "conversation": 30, "personality": 20, "goals": 15}


def test_60_participants_yields_exact_30_unique_pairs_deterministically(test_repo):
    seed_60_participants(test_repo, seed=42, check_in_all=True, opt_out_count=4)
    event = test_repo.get_active_event("beyond-the-bio")
    matchables = load_matchable_participants(test_repo, event["id"])
    assert len(matchables) == 60

    r1 = generate_pairwise_matching(matchables, set(), set(), DEFAULT_WEIGHTS, round_type="comfort")
    r2 = generate_pairwise_matching(matchables, set(), set(), DEFAULT_WEIGHTS, round_type="comfort")

    assert len(r1["matches"]) == 30
    assert len(r1["unmatched"]) == 0
    seen = set()
    for m in r1["matches"]:
        assert len(m["member_ids"]) == 2
        for pid in m["member_ids"]:
            assert pid not in seen
            seen.add(pid)
    assert len(seen) == 60
    # Deterministic reproducibility
    assert [m["member_ids"] for m in r1["matches"]] == [m["member_ids"] for m in r2["matches"]]


def test_odd_attendance_reports_one_unmatched(test_repo):
    created = seed_60_participants(test_repo, seed=7, check_in_all=True)
    # Mark one participant as absent / not checked in -> 59 eligible
    test_repo.update_participant(created[-1]["id"], {"checked_in": False, "status": "assessed"})
    event = test_repo.get_active_event("beyond-the-bio")
    matchables = load_matchable_participants(test_repo, event["id"])

    res = generate_pairwise_matching(matchables, set(), set(), DEFAULT_WEIGHTS)
    assert res["eligible_count"] == 59
    assert len(res["matches"]) == 29
    assert len(res["unmatched"]) == 1


def test_language_isolation_no_shows_withdrawals_exclusions_and_no_repeats(test_repo):
    created = seed_60_participants(test_repo, seed=11, check_in_all=True)
    event = test_repo.get_active_event("beyond-the-bio")

    # 1. Participant 0 speaks only Klingon-like rare language -> no compatible partner
    test_repo.update_participant(created[0]["id"], {"preferred_languages": ["Esperanto"]})
    # 2. Participant 1 withdrawn
    test_repo.update_participant(created[1]["id"], {"status": "withdrawn", "checked_in": False})
    # 3. Participant 2 not checked in
    test_repo.update_participant(created[2]["id"], {"checked_in": False})
    # 4. Pairing exclusion between Participant 3 and Participant 4
    p3_id, p4_id = created[3]["id"], created[4]["id"]
    test_repo.create_exclusion(event["id"], p3_id, p4_id, "requested", "organiser", None)

    excluded = {canonical_pair(p3_id, p4_id)}
    matchables = load_matchable_participants(test_repo, event["id"])

    r1 = generate_pairwise_matching(matchables, excluded, set(), DEFAULT_WEIGHTS, round_type="comfort")
    # 58 eligible (excluding withdrawn + absent), 1 has no shared language -> 57 matchable -> 28 pairs + 2 unmatched (p0 + 1 odd)
    assert r1["eligible_count"] == 58
    assert len(r1["matches"]) == 28
    unmatched_ids = {u["id"] for u in r1["unmatched"]}
    assert created[0]["id"] in unmatched_ids
    for m in r1["matches"]:
        assert canonical_pair(m["member_ids"][0], m["member_ids"][1]) != canonical_pair(p3_id, p4_id)

    # Round 2: exclude all Round 1 pairs
    prior_pairs = {canonical_pair(m["member_ids"][0], m["member_ids"][1]) for m in r1["matches"]}
    r2 = generate_pairwise_matching(
        matchables, excluded, prior_pairs, DEFAULT_WEIGHTS, round_type="unexpected", allow_repeat_matches=False
    )
    r2_pairs = {canonical_pair(m["member_ids"][0], m["member_ids"][1]) for m in r2["matches"]}
    assert len(r2_pairs & prior_pairs) == 0


def test_round3_connection_circles_sizes_4_to_6(test_repo):
    seed_60_participants(test_repo, seed=99, check_in_all=True)
    event = test_repo.get_active_event("beyond-the-bio")
    matchables = load_matchable_participants(test_repo, event["id"])

    res = generate_connection_circles(matchables, set(), set(), DEFAULT_WEIGHTS, target_size=4)
    assert len(res["unmatched"]) == 0
    assigned = set()
    for m in res["matches"]:
        assert 4 <= len(m["member_ids"]) <= 6
        for pid in m["member_ids"]:
            assert pid not in assigned
            assigned.add(pid)
    assert len(assigned) == 60

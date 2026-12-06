"""
NetworkX maximum-weight matching engine with hard constraint enforcement,
deterministic tie-breaking, odd-attendance reporting, Round 3 Connection Circles,
and manual swap validation.
"""
from __future__ import annotations

from itertools import combinations
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import networkx as nx

from app.services.compatibility import (
    MatchableParticipant,
    compute_pair_compatibility,
)


def canonical_pair(a_id: str, b_id: str) -> Tuple[str, str]:
    return (a_id, b_id) if a_id < b_id else (b_id, a_id)


def shares_language(p1: MatchableParticipant, p2: MatchableParticipant) -> bool:
    langs1 = {l.strip().lower() for l in p1.languages if l.strip()}
    langs2 = {l.strip().lower() for l in p2.languages if l.strip()}
    return bool(langs1 & langs2)


def is_eligible_for_round(p: MatchableParticipant) -> bool:
    return bool(p.checked_in) and p.status != "withdrawn" and p.status != "deleted"


def pair_violates_hard_constraints(
    p1: MatchableParticipant,
    p2: MatchableParticipant,
    excluded_pairs: Set[Tuple[str, str]],
    prior_pairs: Set[Tuple[str, str]],
    allow_repeat_matches: bool,
) -> Optional[str]:
    if p1.id == p2.id:
        return "Cannot pair a participant with themselves."
    if not is_eligible_for_round(p1) or not is_eligible_for_round(p2):
        return "Both participants must be checked in and not withdrawn."
    if not shares_language(p1, p2):
        return f"Participants {p1.participant_code} and {p2.participant_code} do not share a conversation language."
    cp = canonical_pair(p1.id, p2.id)
    if cp in excluded_pairs:
        return f"Participants {p1.participant_code} and {p2.participant_code} have an active do-not-pair restriction."
    if not allow_repeat_matches and cp in prior_pairs:
        return f"Participants {p1.participant_code} and {p2.participant_code} already met in a previous round."
    return None


def generate_pairwise_matching(
    participants: List[MatchableParticipant],
    excluded_pairs: Set[Tuple[str, str]],
    prior_pairs: Set[Tuple[str, str]],
    weights: Dict[str, float],
    round_type: str = "comfort",
    allow_repeat_matches: bool = False,
) -> Dict[str, Any]:
    """
    Runs NetworkX max_weight_matching(G, maxcardinality=True, weight='weight')
    with deterministic node ordering and tie-breaking.
    """
    eligible = sorted([p for p in participants if is_eligible_for_round(p)], key=lambda p: (p.participant_code, p.id))
    ineligible = [p for p in participants if not is_eligible_for_round(p)]

    graph = nx.Graph()
    for p in eligible:
        graph.add_node(p.id)

    n = len(eligible)
    pair_details: Dict[Tuple[str, str], Dict[str, Any]] = {}
    pair_index = 0
    total_pairs = max(1, (n * (n - 1)) // 2)

    for i in range(n):
        for j in range(i + 1, n):
            p1, p2 = eligible[i], eligible[j]
            pair_index += 1
            reason = pair_violates_hard_constraints(
                p1, p2, excluded_pairs, prior_pairs, allow_repeat_matches
            )
            if reason is not None:
                continue
            comp = compute_pair_compatibility(p1, p2, weights=weights, round_type=round_type)
            cp = canonical_pair(p1.id, p2.id)
            pair_details[cp] = comp
            # Deterministic tiny epsilon so equal compatibility scores always resolve identically
            tie_break = (total_pairs - pair_index) * 1e-9
            graph.add_edge(p1.id, p2.id, weight=comp["total_score"] + tie_break)

    raw_matching = nx.max_weight_matching(graph, maxcardinality=True, weight="weight")

    by_id = {p.id: p for p in eligible}
    sorted_pairs: List[Tuple[str, str]] = []
    for u, v in raw_matching:
        p_u, p_v = by_id[u], by_id[v]
        if (p_u.participant_code, p_u.id) <= (p_v.participant_code, p_v.id):
            sorted_pairs.append((u, v))
        else:
            sorted_pairs.append((v, u))

    sorted_pairs.sort(key=lambda pair: (by_id[pair[0]].participant_code, by_id[pair[1]].participant_code))

    matched_ids: Set[str] = set()
    matches_out: List[Dict[str, Any]] = []
    tables_out: List[Dict[str, Any]] = []

    for idx, (u, v) in enumerate(sorted_pairs, start=1):
        matched_ids.add(u)
        matched_ids.add(v)
        cp = canonical_pair(u, v)
        comp = pair_details[cp]
        tables_out.append(
            {
                "table_number": idx,
                "table_label": f"Table {idx}",
                "capacity": 2,
            }
        )
        matches_out.append(
            {
                "table_number": idx,
                "member_ids": [u, v],
                "compatibility_score": comp["total_score"],
                "score_breakdown": comp["breakdown"],
                "explanation_template": comp["explanation"],
                "conversation_starters": comp["conversation_starters"],
            }
        )

    unmatched = [
        {
            "id": p.id,
            "participant_code": p.participant_code,
            "preferred_name": p.preferred_name,
            "reason": _unmatched_reason(p, eligible, excluded_pairs, prior_pairs, allow_repeat_matches),
        }
        for p in eligible
        if p.id not in matched_ids
    ]

    return {
        "tables": tables_out,
        "matches": matches_out,
        "unmatched": unmatched,
        "ineligible_count": len(ineligible),
        "eligible_count": len(eligible),
    }


def _unmatched_reason(
    p: MatchableParticipant,
    eligible: List[MatchableParticipant],
    excluded_pairs: Set[Tuple[str, str]],
    prior_pairs: Set[Tuple[str, str]],
    allow_repeat_matches: bool,
) -> str:
    valid_neighbors = 0
    for other in eligible:
        if other.id == p.id:
            continue
        if pair_violates_hard_constraints(p, other, excluded_pairs, prior_pairs, allow_repeat_matches) is None:
            valid_neighbors += 1
    if valid_neighbors == 0:
        return "No eligible partner satisfied language, exclusion, and repeat-match constraints."
    return "Odd attendance or global cardinality optimisation left this participant unmatched (organiser may approve an eligible group of 3)."


def generate_connection_circles(
    participants: List[MatchableParticipant],
    excluded_pairs: Set[Tuple[str, str]],
    prior_pairs: Set[Tuple[str, str]],
    weights: Dict[str, float],
    target_size: int = 4,
    allow_repeat_matches: bool = True,
) -> Dict[str, Any]:
    """
    Builds Round 3 ('The Connection Circle') groups of 4 to 6 participants,
    validating ALL pairwise hard constraints inside every circle.
    """
    target_size = max(4, min(6, target_size))
    eligible = sorted([p for p in participants if is_eligible_for_round(p)], key=lambda p: (p.participant_code, p.id))
    by_id = {p.id: p for p in eligible}

    # Precompute valid pairwise scores
    pair_scores: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for i in range(len(eligible)):
        for j in range(i + 1, len(eligible)):
            p1, p2 = eligible[i], eligible[j]
            if pair_violates_hard_constraints(p1, p2, excluded_pairs, prior_pairs, allow_repeat_matches) is None:
                pair_scores[canonical_pair(p1.id, p2.id)] = compute_pair_compatibility(
                    p1, p2, weights=weights, round_type="comfort"
                )

    remaining: List[str] = [p.id for p in eligible]
    groups: List[List[str]] = []

    while len(remaining) >= 4:
        # Determine ideal size for this group so we avoid leaving < 4 at the end where possible
        if len(remaining) in (4, 5, 6):
            desired = len(remaining)
        elif len(remaining) == 7:
            desired = 4  # leaves 3 or we can do 7? Wait: 4 leaves 3 unmatched, whereas 6 leaves 1. Best if >=8 -> 4+4.
        else:
            desired = target_size

        seed_id = remaining[0]
        group = [seed_id]
        candidates = remaining[1:]

        while len(group) < desired:
            best_cand = None
            best_avg = -1.0
            for cid in candidates:
                if all(canonical_pair(cid, gid) in pair_scores for gid in group):
                    avg = sum(pair_scores[canonical_pair(cid, gid)]["total_score"] for gid in group) / len(group)
                    if avg > best_avg:
                        best_avg = avg
                        best_cand = cid
            if best_cand is None:
                break
            group.append(best_cand)
            candidates.remove(best_cand)

        if len(group) >= 4:
            groups.append(group)
            for gid in group:
                remaining.remove(gid)
        else:
            # Cannot form a valid circle of 4 starting from seed_id; set seed aside and continue
            remaining.remove(seed_id)

    # Try placing any 1-3 remaining eligible participants into existing groups of size < 6
    still_unmatched: List[str] = []
    for pid in list(remaining):
        placed = False
        for g in groups:
            if len(g) < 6 and all(canonical_pair(pid, gid) in pair_scores for gid in g):
                g.append(pid)
                placed = True
                break
        if not placed:
            still_unmatched.append(pid)

    # Also include any skipped seeds that weren't placed
    placed_all = {pid for g in groups for pid in g}
    unmatched_ids = [p.id for p in eligible if p.id not in placed_all]

    tables_out: List[Dict[str, Any]] = []
    matches_out: List[Dict[str, Any]] = []
    for idx, group in enumerate(groups, start=1):
        sub_scores = [pair_scores[canonical_pair(a, b)]["total_score"] for a, b in combinations(group, 2)]
        avg_score = round(sum(sub_scores) / len(sub_scores), 2) if sub_scores else 0.0
        # Shared interests consented by all members in circle
        common_interests = set(by_id[group[0]].interests)
        for gid in group[1:]:
            common_interests &= set(by_id[gid].interests)
        all_consent = all(by_id[gid].consent_share_interests for gid in group)
        shared_list = sorted(common_interests) if all_consent else []
        explanation = (
            f"Connection Circle of {len(group)} sharing a common language"
            + (f" and interest in {', '.join(shared_list)}" if shared_list else "")
            + "."
        )
        starters = [
            "What has been the most surprising or memorable story you heard in an earlier round today?",
            "If this table had to plan a weekend trip together, what kind of experience would everyone vote for?",
            "What is one skill or perspective you'd love to learn from someone at this table?",
        ]
        tables_out.append({"table_number": idx, "table_label": f"Circle Table {idx}", "capacity": len(group)})
        matches_out.append(
            {
                "table_number": idx,
                "member_ids": group,
                "compatibility_score": avg_score,
                "score_breakdown": {"pairwise_average": avg_score, "group_size": len(group)},
                "explanation_template": explanation,
                "conversation_starters": starters,
            }
        )

    unmatched = [
        {
            "id": p.id,
            "participant_code": p.participant_code,
            "preferred_name": p.preferred_name,
            "reason": "Could not be placed in a 4–6 person Connection Circle without violating pairing or language constraints.",
        }
        for p in eligible
        if p.id in unmatched_ids
    ]

    return {
        "tables": tables_out,
        "matches": matches_out,
        "unmatched": unmatched,
        "ineligible_count": len(participants) - len(eligible),
        "eligible_count": len(eligible),
    }


def validate_group_constraints(
    member_ids: List[str],
    by_id: Dict[str, MatchableParticipant],
    excluded_pairs: Set[Tuple[str, str]],
    prior_pairs: Set[Tuple[str, str]],
    allow_repeat_matches: bool,
) -> Optional[str]:
    if len(set(member_ids)) != len(member_ids):
        return "Duplicate participant inside the same match."
    for a, b in combinations(member_ids, 2):
        err = pair_violates_hard_constraints(
            by_id[a], by_id[b], excluded_pairs, prior_pairs, allow_repeat_matches
        )
        if err:
            return err
    return None


def score_group_members(
    member_ids: List[str],
    by_id: Dict[str, MatchableParticipant],
    weights: Dict[str, float],
    round_type: str,
) -> Dict[str, Any]:
    if len(member_ids) == 2:
        comp = compute_pair_compatibility(by_id[member_ids[0]], by_id[member_ids[1]], weights=weights, round_type=round_type)
        return {
            "compatibility_score": comp["total_score"],
            "score_breakdown": comp["breakdown"],
            "explanation_template": comp["explanation"],
            "conversation_starters": comp["conversation_starters"],
        }
    pair_comps = [
        compute_pair_compatibility(by_id[a], by_id[b], weights=weights, round_type=round_type)
        for a, b in combinations(member_ids, 2)
    ]
    avg = round(sum(c["total_score"] for c in pair_comps) / len(pair_comps), 2) if pair_comps else 0.0
    return {
        "compatibility_score": avg,
        "score_breakdown": {"pairwise_average": avg, "group_size": len(member_ids)},
        "explanation_template": f"Organiser-approved group of {len(member_ids)} meeting in a shared conversation language.",
        "conversation_starters": pair_comps[0]["conversation_starters"] if pair_comps else [],
    }

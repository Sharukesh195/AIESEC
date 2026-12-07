"""
Fixed dinner seating: splits guests into tables of (usually) 4 for the whole evening.

How it works:
1. Every allowed pair of guests gets a score: the normal compatibility score (0-100)
   plus a small bonus when their "topic I could talk about for hours" answers overlap.
2. Talkative guests are dealt across tables first, then the remaining seats are filled
   greedily with the best-fitting guest.
3. A seeded local search keeps swapping two guests between tables whenever it raises the
   total score, so the last tables do not end up with "leftovers".
4. Any guest who still breaks a hard rule is moved to a table where they break none, or
   left unseated (with a warning naming them) so the organiser can seat them by hand.

Hard rules (never broken): shared conversation language, organiser exclusions and
companions (people who came together) never share a table.
"""
from __future__ import annotations

import random
import re
from collections import Counter
from itertools import combinations
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from app.services.compatibility import MatchableParticipant, compute_pair_compatibility
from app.services.matcher import canonical_pair, shares_language

TALKATIVE_E_RAW = 3.5  # Mini-IPIP extraversion on the 1-5 scale (62.5%)
TOPIC_BONUS = 10.0  # points added to a pair score at full topic overlap
NO_TALKER_PENALTY = 25.0
ALL_TALKERS_PENALTY = 25.0
VIOLATION_PENALTY = 1000.0

_STOPWORDS = {
    "a", "an", "and", "are", "about", "for", "from", "how", "i", "in", "into", "is", "it", "its",
    "my", "of", "on", "or", "so", "that", "the", "their", "this", "to", "with", "why", "what", "all",
    "anything", "things", "stuff", "talk", "talking", "can", "could", "hours", "really", "love",
}


def table_sizes(n: int, size: int = 4) -> List[int]:
    """Split n guests into tables of `size`, never leaving a table of 1 or 2.

    One guest left over joins a table (size + 1); two or more left over get one more table,
    with guests spread evenly. For size 4: remainder 1 -> one table of 5, remainder 2 ->
    two tables of 3, remainder 3 -> one table of 3. If an extra table would leave tables
    under 3 (e.g. 5 guests at size 3), the leftovers join the existing tables instead.
    """
    if n <= 0:
        return []
    if n <= size + 1:
        return [n]
    full, rem = divmod(n, size)
    count = full if rem <= 1 or n // (full + 1) < 3 else full + 1
    base, extra = divmod(n, count)
    return [base + 1] * extra + [base] * (count - extra)


def is_talkative(p: MatchableParticipant) -> bool:
    if p.has_personality and p.extraversion_raw is not None:
        return p.extraversion_raw >= TALKATIVE_E_RAW
    return p.initiation_style == "initiate"


def _topic_tokens(text: Optional[str]) -> Set[str]:
    if not text:
        return set()
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS}


def topic_similarity(a: Optional[str], b: Optional[str]) -> float:
    """Word overlap (Jaccard) between two free-text topics, 0..1."""
    ta, tb = _topic_tokens(a), _topic_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _companion_links(participant_rows: Iterable[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], str, Optional[str]]]:
    """(guest row, companion email, id of the guest with that email or None) for every listed companion."""
    rows = [r for r in participant_rows if r.get("status") != "deleted"]
    by_email = {str(r["email"]).strip().lower(): r["id"] for r in rows}
    links = []
    for r in rows:
        for email in r.get("companion_emails") or []:
            email = str(email).strip().lower()
            links.append((r, email, by_email.get(email)))
    return links


def companion_exclusions(participant_rows: Iterable[Dict[str, Any]]) -> Set[Tuple[str, str]]:
    """Pairs of guests who said they are coming together (matched by email)."""
    return {
        canonical_pair(r["id"], other)
        for r, _, other in _companion_links(participant_rows)
        if other and other != r["id"]
    }


def unknown_companion_emails(participant_rows: Iterable[Dict[str, Any]]) -> List[Tuple[str, str]]:
    """(participant code, email) for companion emails no registered guest uses, so organisers can check them."""
    return [(r["participant_code"], email) for r, email, other in _companion_links(participant_rows) if other is None]


class _Problem:
    def __init__(self, guests: List[MatchableParticipant], excluded: Set[Tuple[str, str]], weights: Dict[str, float]):
        self.guests = guests
        n = len(guests)
        self.talk = [is_talkative(g) for g in guests]
        self.allowed = [[False] * n for _ in range(n)]
        self.value = [[0.0] * n for _ in range(n)]
        self.comp: Dict[Tuple[int, int], Dict[str, Any]] = {}
        for i, j in combinations(range(n), 2):
            a, b = guests[i], guests[j]
            ok = shares_language(a, b) and canonical_pair(a.id, b.id) not in excluded
            self.allowed[i][j] = self.allowed[j][i] = ok
            comp = compute_pair_compatibility(a, b, weights=weights, round_type="comfort")
            self.comp[(i, j)] = comp
            v = comp["total_score"] + TOPIC_BONUS * topic_similarity(a.talk_for_hours_topic, b.talk_for_hours_topic)
            self.value[i][j] = self.value[j][i] = v

    def table_value(self, t: Sequence[int]) -> float:
        if len(t) < 2:
            return 0.0
        total, bad, pairs = 0.0, 0, 0
        for i, j in combinations(t, 2):
            pairs += 1
            total += self.value[i][j]
            if not self.allowed[i][j]:
                bad += 1
        score = total / pairs - VIOLATION_PENALTY * bad
        talkers = sum(self.talk[i] for i in t)
        if talkers == 0:  # also when talkers are scarce, so they spread one per table
            score -= NO_TALKER_PENALTY
        if talkers == len(t):
            score -= ALL_TALKERS_PENALTY
        return score

    def violations(self, t: Sequence[int]) -> int:
        return sum(1 for i, j in combinations(t, 2) if not self.allowed[i][j])


def _initial_tables(prob: _Problem, idx: List[int], sizes: List[int]) -> List[List[int]]:
    tables: List[List[int]] = [[] for _ in sizes]
    talkers = [i for i in idx if prob.talk[i]]
    others = [i for i in idx if not prob.talk[i]]
    # Deal one talkative guest per table, then treat the rest as normal guests
    for k, i in enumerate(talkers[: len(tables)]):
        tables[k].append(i)
    pool = talkers[len(tables):] + others
    for k, t in enumerate(tables):
        while len(t) < sizes[k] and pool:
            def fit(c: int) -> Tuple[int, float]:
                ok = all(prob.allowed[c][m] for m in t)
                avg = sum(prob.value[c][m] for m in t) / len(t) if t else 0.0
                return (1 if ok else 0, avg)
            best = max(pool, key=fit)
            t.append(best)
            pool.remove(best)
    return tables


def _improve(prob: _Problem, tables: List[List[int]], rng: random.Random, iters: int) -> List[List[int]]:
    tables = [list(t) for t in tables]
    vals = [prob.table_value(t) for t in tables]
    if len(tables) < 2:
        return tables
    for _ in range(iters):
        a, b = rng.sample(range(len(tables)), 2)
        i, j = rng.randrange(len(tables[a])), rng.randrange(len(tables[b]))
        tables[a][i], tables[b][j] = tables[b][j], tables[a][i]
        va, vb = prob.table_value(tables[a]), prob.table_value(tables[b])
        if va + vb > vals[a] + vals[b] + 1e-9:
            vals[a], vals[b] = va, vb
        else:
            tables[a][i], tables[b][j] = tables[b][j], tables[a][i]
    return tables


def _enforce_hard_rules(prob: _Problem, tables: List[List[int]], max_size: int) -> Tuple[List[List[int]], List[int]]:
    """Make sure no table breaks a hard rule; returns (tables, guests who could not be seated).

    Guests are taken out of a table while it breaks a rule (the one with the most clashes
    first), tables left with fewer than 3 guests are broken up, and every guest taken out
    is re-seated at the smallest table where they break no rule, or else left unseated.
    """
    tables = [list(t) for t in tables]
    loose: List[int] = []
    for t in tables:
        while prob.violations(t):
            worst = max(
                t,
                key=lambda i: (
                    sum(not prob.allowed[i][m] for m in t if m != i),
                    -sum(prob.value[i][m] for m in t if m != i),
                ),
            )
            t.remove(worst)
            loose.append(worst)
    if len(tables) > 1:
        for t in tables:
            if len(t) < 3:
                loose.extend(t)
                t.clear()
    tables = [t for t in tables if t]
    unseated: List[int] = []
    for i in loose:
        fits = [t for t in tables if len(t) < max_size and all(prob.allowed[i][m] for m in t)]
        if fits:
            min(fits, key=lambda t: (len(t), -sum(prob.value[i][m] for m in t) / len(t))).append(i)
        else:
            unseated.append(i)
    return tables, unseated


def _describe(prob: _Problem, t: List[int]) -> Dict[str, Any]:
    members = [prob.guests[i] for i in t]
    pair_scores = [prob.comp[(min(i, j), max(i, j))]["total_score"] for i, j in combinations(t, 2)]
    avg = round(sum(pair_scores) / len(pair_scores), 2) if pair_scores else 0.0
    all_consent = all(m.consent_share_interests for m in members)
    counts = Counter(lbl for m in members for lbl in m.interests)
    shared = sorted([lbl for lbl, c in counts.items() if c >= 2], key=lambda l: (-counts[l], l)) if all_consent else []
    explanation = f"Dinner table of {len(t)}" + (f" with a shared love of {', '.join(s.lower() for s in shared[:2])}" if shared else "") + "."
    starters: List[str] = []
    if shared:
        starters.append(f"Most of this table picked {shared[0]}. What got each of you into it?")
    starters += [
        "What's a small thing that made your week better than expected?",
        "If this table had to plan a weekend trip together, where would everyone vote to go?",
        "What's one skill you'd love to learn from someone at this table?",
    ]
    return {
        "compatibility_score": avg,
        "score_breakdown": {
            "pairwise_average": avg,
            "group_size": len(t),
            "talkative_guests": sum(prob.talk[i] for i in t),
            "shared_interests": shared,
        },
        "explanation_template": explanation,
        "conversation_starters": starters[:3],
    }


def generate_fixed_tables(
    participants: List[MatchableParticipant],
    excluded_pairs: Set[Tuple[str, str]],
    weights: Dict[str, float],
    table_size: int = 4,
    require_check_in: bool = False,
    seed: int = 0,
    iters: int = 20000,
    restarts: int = 5,
) -> Dict[str, Any]:
    """Seat everyone at fixed tables. Same output shape as the other matchers, plus `warnings`."""
    table_size = max(3, int(table_size))  # the round schema caps capacity at 8
    active = [p for p in participants if p.status not in ("withdrawn", "deleted")]
    eligible = sorted(
        [p for p in active if p.checked_in or not require_check_in],
        key=lambda p: (p.participant_code, p.id),
    )
    warnings: List[str] = []

    # Guests with nobody they can sit with (e.g. no shared language) cannot be seated
    def has_partner(p: MatchableParticipant) -> bool:
        return any(
            q.id != p.id and shares_language(p, q) and canonical_pair(p.id, q.id) not in excluded_pairs
            for q in eligible
        )

    partnered = {p.id: has_partner(p) for p in eligible}
    seatable = [p for p in eligible if partnered[p.id]]
    unseatable = [p for p in eligible if not partnered[p.id]]
    no_partner_reason = "No other guest shares a conversation language or every possible tablemate is excluded."
    clash_reason = "Could not be seated without breaking a seating rule (language, do-not-pair or companions). Seat them by hand."
    left_over: List[MatchableParticipant] = []

    tables_out: List[Dict[str, Any]] = []
    matches_out: List[Dict[str, Any]] = []
    if len(seatable) >= 2:
        prob = _Problem(seatable, excluded_pairs, weights)
        sizes = table_sizes(len(seatable), table_size)
        n_talkers = sum(prob.talk)
        if n_talkers < len(sizes):
            warnings.append(
                f"Only {n_talkers} talkative guests for {len(sizes)} tables, so some tables will have none."
            )
        start = _initial_tables(prob, list(range(len(seatable))), sizes)
        best = start
        best_score = sum(prob.table_value(t) for t in start)
        for r in range(max(1, restarts)):
            cand = _improve(prob, start, random.Random(seed + r), iters)
            score = sum(prob.table_value(t) for t in cand)
            if score > best_score + 1e-9:
                best, best_score = cand, score
        best, dropped = _enforce_hard_rules(prob, best, max_size=table_size + 1)
        left_over = sorted((seatable[i] for i in dropped), key=lambda p: (p.participant_code, p.id))
        if left_over:
            codes = ", ".join(p.participant_code for p in left_over)
            warnings.append(
                f"{len(left_over)} guest(s) could not be seated without breaking a seating rule: {codes}. Seat them by hand."
            )
        ordered = [sorted(t, key=lambda i: (seatable[i].participant_code, seatable[i].id)) for t in best]
        ordered.sort(key=lambda t: (seatable[t[0]].participant_code, seatable[t[0]].id))
        for k, t in enumerate(ordered, start=1):
            tables_out.append({"table_number": k, "table_label": f"Table {k}", "capacity": len(t)})
            matches_out.append({"table_number": k, "member_ids": [seatable[i].id for i in t], **_describe(prob, t)})
    else:
        unseatable = eligible

    unmatched = [
        {"id": p.id, "participant_code": p.participant_code, "preferred_name": p.preferred_name, "reason": reason}
        for group, reason in ((unseatable, no_partner_reason), (left_over, clash_reason))
        for p in group
    ]
    return {
        "tables": tables_out,
        "matches": matches_out,
        "unmatched": unmatched,
        "ineligible_count": len(participants) - len(eligible),
        "eligible_count": len(eligible),
        "warnings": warnings,
    }

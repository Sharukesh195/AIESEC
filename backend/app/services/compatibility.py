"""
Compatibility calculation engine and template-based explanation / starter generator.
All scoring rules are deterministic, symmetric, and bounded to [0, 100].
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass(frozen=True)
class MatchableParticipant:
    id: str
    participant_code: str
    preferred_name: str
    languages: Set[str]
    interests: List[str]  # ordered labels
    interest_slugs: Set[str]
    consent_share_interests: bool
    has_personality: bool
    extraversion_raw: Optional[float]
    agreeableness_raw: Optional[float]
    intellect_raw: Optional[float]
    conversation_depth: str
    initiation_style: str
    conversation_pace: str
    partner_preference: str
    event_goal: str
    different_energy_openness: str
    talk_for_hours_topic: Optional[str]
    checked_in: bool
    status: str


def interest_compatibility(p1: MatchableParticipant, p2: MatchableParticipant) -> Tuple[float, List[str]]:
    shared_slugs = p1.interest_slugs & p2.interest_slugs
    shared_labels = [lbl for lbl in p1.interests if lbl in set(p2.interests)]
    score = min(1.0, len(shared_slugs) / 3.0)
    return round(score, 4), shared_labels


def _depth_or_pace_score(val1: str, val2: str, flex_value: str) -> float:
    if val1 == val2:
        return 1.0
    if val1 == flex_value or val2 == flex_value:
        return 0.75
    return 0.25


def _initiation_score(i1: str, i2: str) -> float:
    pair = {i1, i2}
    if pair == {"initiate", "prefer_other"}:
        return 1.0
    if i1 == "depends" and i2 == "depends":
        return 1.0
    if "depends" in pair:
        return 0.75
    if i1 == "initiate" and i2 == "initiate":
        return 0.75
    return 0.50


def _directional_energy_score(pref: str, own_e: float, other_e: float) -> float:
    diff_norm = abs(own_e - other_e) / 4.0  # in [0, 1]
    if pref == "no_preference":
        return 0.85
    if pref == "prefer_similar":
        return max(0.0, min(1.0, 1.0 - diff_norm))
    # pref == "yes" (enjoys meeting someone with different social energy)
    return max(0.0, min(1.0, 0.4 + 0.6 * diff_norm))


def conversation_compatibility(p1: MatchableParticipant, p2: MatchableParticipant) -> Tuple[float, Dict[str, float]]:
    depth = _depth_or_pace_score(p1.conversation_depth, p2.conversation_depth, "mix")
    pace = _depth_or_pace_score(p1.conversation_pace, p2.conversation_pace, "either")
    initiation = _initiation_score(p1.initiation_style, p2.initiation_style)

    components = [depth, pace, initiation]
    detail: Dict[str, float] = {
        "depth": round(depth, 4),
        "pace": round(pace, 4),
        "initiation": round(initiation, 4),
    }

    if (
        p1.has_personality
        and p2.has_personality
        and p1.extraversion_raw is not None
        and p2.extraversion_raw is not None
    ):
        s12 = _directional_energy_score(p1.different_energy_openness, p1.extraversion_raw, p2.extraversion_raw)
        s21 = _directional_energy_score(p2.different_energy_openness, p2.extraversion_raw, p1.extraversion_raw)
        energy = (s12 + s21) / 2.0
        components.append(energy)
        detail["social_energy"] = round(energy, 4)

    avg = sum(components) / len(components)
    return round(avg, 4), detail


def _is_open_to_difference(p: MatchableParticipant) -> bool:
    if p.partner_preference == "similar" or p.different_energy_openness == "prefer_similar":
        return False
    return p.partner_preference == "different" or p.different_energy_openness == "yes" or p.partner_preference == "open"


def personality_compatibility(
    p1: MatchableParticipant,
    p2: MatchableParticipant,
    round_type: str = "comfort",
) -> Tuple[Optional[float], str]:
    """
    Returns (score in [0, 1] or None if unavailable, mode_used).
    Standard similarity: 1 - ((|E1-E2| + |A1-A2| + |O1-O2|) / 12)
    Round 2 ('unexpected'): rewards difference ONLY if BOTH participants expressed openness;
    otherwise falls back to regular similarity.
    """
    if (
        not p1.has_personality
        or not p2.has_personality
        or p1.extraversion_raw is None
        or p2.extraversion_raw is None
        or p1.agreeableness_raw is None
        or p2.agreeableness_raw is None
        or p1.intellect_raw is None
        or p2.intellect_raw is None
    ):
        return None, "unavailable"

    dist = (
        abs(p1.extraversion_raw - p2.extraversion_raw)
        + abs(p1.agreeableness_raw - p2.agreeableness_raw)
        + abs(p1.intellect_raw - p2.intellect_raw)
    ) / 12.0

    if round_type == "unexpected" and _is_open_to_difference(p1) and _is_open_to_difference(p2):
        # Reward complementary distance cleanly in [0, 1]
        return round(max(0.0, min(1.0, dist)), 4), "complementary_unexpected"

    return round(max(0.0, min(1.0, 1.0 - dist)), 4), "similarity"


def goal_compatibility(p1: MatchableParticipant, p2: MatchableParticipant) -> float:
    return 1.0 if p1.event_goal == p2.event_goal else 0.0


def compute_pair_compatibility(
    p1: MatchableParticipant,
    p2: MatchableParticipant,
    weights: Dict[str, float],
    round_type: str = "comfort",
) -> Dict[str, Any]:
    """
    Compute total compatibility in [0, 100], detailed breakdown, factual permission-approved
    explanation, and personalised conversation starters.
    """
    c_int, shared_interests = interest_compatibility(p1, p2)
    c_conv, conv_detail = conversation_compatibility(p1, p2)
    c_pers, pers_mode = personality_compatibility(p1, p2, round_type=round_type)
    c_goal = goal_compatibility(p1, p2)

    w_int = float(weights.get("interests", 35.0))
    w_conv = float(weights.get("conversation", 30.0))
    w_pers = float(weights.get("personality", 20.0))
    w_goal = float(weights.get("goals", 15.0))

    if c_pers is None:
        # Proportionally rescale remaining weights to sum to 100
        avail = w_int + w_conv + w_goal
        if avail <= 0:
            eff_int, eff_conv, eff_pers, eff_goal = 50.0, 35.0, 0.0, 15.0
        else:
            scale = 100.0 / avail
            eff_int = w_int * scale
            eff_conv = w_conv * scale
            eff_pers = 0.0
            eff_goal = w_goal * scale
        total = eff_int * c_int + eff_conv * c_conv + eff_goal * c_goal
        rescaled = True
    else:
        eff_int, eff_conv, eff_pers, eff_goal = w_int, w_conv, w_pers, w_goal
        total = eff_int * c_int + eff_conv * c_conv + eff_pers * c_pers + eff_goal * c_goal
        rescaled = False

    total = round(max(0.0, min(100.0, total)), 2)

    # Permission-approved shared interests only
    disclosable_interests = (
        shared_interests if (p1.consent_share_interests and p2.consent_share_interests) else []
    )

    explanation = build_template_explanation(p1, p2, disclosable_interests, round_type)
    starters = build_conversation_starters(p1, p2, disclosable_interests, round_type)

    return {
        "total_score": total,
        "disclosable_shared_interests": disclosable_interests,
        "explanation": explanation,
        "conversation_starters": starters,
        "breakdown": {
            "interest_component": c_int,
            "conversation_component": c_conv,
            "conversation_detail": conv_detail,
            "personality_component": c_pers,
            "personality_mode": pers_mode,
            "goal_component": c_goal,
            "weights_rescaled_for_opt_out": rescaled,
            "effective_weights": {
                "interests": round(eff_int, 2),
                "conversation": round(eff_conv, 2),
                "personality": round(eff_pers, 2),
                "goals": round(eff_goal, 2),
            },
        },
    }


def _format_list(items: List[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0].lower()
    if len(items) == 2:
        return f"{items[0].lower()} and {items[1].lower()}"
    return f"{', '.join(i.lower() for i in items[:-1])}, and {items[-1].lower()}"


def build_template_explanation(
    p1: MatchableParticipant,
    p2: MatchableParticipant,
    disclosable_interests: List[str],
    round_type: str,
) -> str:
    clauses: List[str] = []
    if disclosable_interests:
        clauses.append(f"enjoy {_format_list(disclosable_interests)}")

    if p1.conversation_depth == p2.conversation_depth:
        depth_text = {
            "deep": "prefer meaningful conversations",
            "lighthearted": "enjoy lighthearted and playful chats",
            "mix": "like a mix of lighthearted banter and deeper topics",
        }.get(p1.conversation_depth)
        if depth_text:
            clauses.append(depth_text)
    elif "mix" in (p1.conversation_depth, p2.conversation_depth):
        clauses.append("share flexible conversation styles")

    if p1.event_goal == p2.event_goal:
        goal_text = {
            "new_friendships": "are both here to build new friendships",
            "professional_networking": "are both looking for genuine networking",
            "new_perspectives": "are excited to explore new perspectives",
            "comfort_zone": "are stepping outside your comfort zones",
            "having_fun": "are here to have a memorable evening",
        }.get(p1.event_goal)
        if goal_text:
            clauses.append(goal_text)

    if round_type == "unexpected" and not clauses:
        return "You were paired for an Unexpected Match to exchange fresh stories and perspectives in a shared language."
    if not clauses:
        return "You share a common conversation language and compatible social preferences for this café round."
    if len(clauses) == 1:
        return f"You both {clauses[0]}."
    return f"You both {' and '.join(clauses[:2])}."


def build_conversation_starters(
    p1: MatchableParticipant,
    p2: MatchableParticipant,
    disclosable_interests: List[str],
    round_type: str,
) -> List[str]:
    starters: List[str] = []
    if disclosable_interests:
        first = disclosable_interests[0]
        starters.append(
            f"You both picked {first}—what is a recent favourite memory, recommendation, or rabbit hole from it?"
        )
    if p1.conversation_depth == "deep" or p2.conversation_depth == "deep":
        starters.append("What is a belief or perspective you've changed your mind about over the past few years?")
    else:
        starters.append("If you could teleport to any café in the world for an afternoon, where are we sitting and what are we ordering?")

    if round_type == "unexpected":
        starters.append("What is something from your routine or background that surprises people when they first meet you?")
    else:
        starters.append("What is one small adventure or project you are looking forward to in the next six months?")

    return starters[:3]

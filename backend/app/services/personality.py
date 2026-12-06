"""
Mini-IPIP personality scoring engine (Extraversion, Agreeableness, Intellect/Imagination)
and deterministic 8-archetype event profile classifier.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

DISCLAIMER = (
    "Entertainment-oriented event profile: Beyond the Bio archetypes are designed as playful "
    "conversation starters for this social café event, not psychological diagnoses or scientifically "
    "established personality types."
)

SUBSCALE_NOTE = (
    "Subscale notice: This questionnaire uses only the 4-item Extraversion, Agreeableness, and "
    "Intellect/Imagination subscales of the public-domain Mini-IPIP (Donnellan et al., 2006). "
    "It does not measure Conscientiousness or Emotional Stability and is not a full Big Five assessment."
)

MINI_IPIP_ITEMS = [
    {"id": "q1", "text": "Am the life of the party.", "trait": "E", "keyed": "+"},
    {"id": "q2", "text": "Sympathize with others' feelings.", "trait": "A", "keyed": "+"},
    {"id": "q3", "text": "Have a vivid imagination.", "trait": "O", "keyed": "+"},
    {"id": "q4", "text": "Don't talk a lot.", "trait": "E", "keyed": "-"},
    {"id": "q5", "text": "Am not really interested in others.", "trait": "A", "keyed": "-"},
    {"id": "q6", "text": "Have difficulty understanding abstract ideas.", "trait": "O", "keyed": "-"},
    {"id": "q7", "text": "Talk to a lot of different people at parties.", "trait": "E", "keyed": "+"},
    {"id": "q8", "text": "Feel others' emotions.", "trait": "A", "keyed": "+"},
    {"id": "q9", "text": "Am not interested in abstract ideas.", "trait": "O", "keyed": "-"},
    {"id": "q10", "text": "Keep in the background.", "trait": "E", "keyed": "-"},
    {"id": "q11", "text": "Am not interested in other people's problems.", "trait": "A", "keyed": "-"},
    {"id": "q12", "text": "Do not have a good imagination.", "trait": "O", "keyed": "-"},
]

ARCHETYPES: Dict[str, Dict[str, object]] = {
    "The Social Butterfly": {
        "description": "Warm, lively, and quick to turn an awkward silence into an easy laugh over espresso.",
        "strengths": [
            "Helps new acquaintances feel instantly welcome",
            "Keeps group energy upbeat and inclusive",
            "Spots playful tangents that spark memorable stories",
        ],
    },
    "The Deep Thinker": {
        "description": "Drawn to curious questions, big ideas, and unhurried café chats that go well past small talk.",
        "strengths": [
            "Asks thoughtful follow-up questions that invite reflection",
            "Explores 'why' behind everyday experiences",
            "Brings fresh, imaginative angles to a conversation",
        ],
    },
    "The Explorer": {
        "description": "Always chasing new perspectives, unfamiliar stories, and unexpected creative connections.",
        "strengths": [
            "Naturally curious about diverse cultures and viewpoints",
            "Turns differences into engaging dialogue",
            "Keeps conversations open-ended and full of discovery",
        ],
    },
    "The Empath": {
        "description": "An attentive listener who notices nuance, validates others, and creates genuine warmth at the table.",
        "strengths": [
            "Creates a safe, relaxed space for honest sharing",
            "Remembers details that make people feel heard",
            "Bridges emotional and practical viewpoints gracefully",
        ],
    },
    "The Observer": {
        "description": "Thoughtful and grounded, preferring unhurried pacing and meaningful one-on-one exchanges.",
        "strengths": [
            "Brings calm, focused attention to every exchange",
            "Offers concise, insightful observations after listening",
            "Appreciates depth over noisy crowd energy",
        ],
    },
    "The Connector": {
        "description": "Energised by people and purpose—skilled at finding common ground and building lasting rapport.",
        "strengths": [
            "Finds shared passions within minutes of meeting",
            "Balances listening with engaging storytelling",
            "Builds natural bridges between personal and career goals",
        ],
    },
    "The Adventurer": {
        "description": "Upbeat, imaginative, and eager to step outside the comfort zone for spontaneous stories.",
        "strengths": [
            "Brings bold energy and playful curiosity",
            "Embraces unfamiliar topics without hesitation",
            "Keeps conversations dynamic and inspiring",
        ],
    },
    "The Chameleon": {
        "description": "Adaptable and balanced across social energies—equally at home in lighthearted banter or deep reflection.",
        "strengths": [
            "Matches the rhythm and comfort level of any partner",
            "Shifts smoothly between playful and reflective topics",
            "Helps diverse personalities feel right at ease",
        ],
    },
    "Interests-Driven Explorer": {
        "description": "Opted out of personality scoring—your event profile highlights your chosen interests and conversation rhythm.",
        "strengths": [
            "Connects directly through shared curiosities and hobbies",
            "Engages according to your preferred conversation pace",
            "Brings authentic stories without personality labels",
        ],
    },
}

VALID_ARCHETYPE_NAMES = [k for k in ARCHETYPES if k != "Interests-Driven Explorer"]


def reverse_score(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > 5:
        raise ValueError(f"Invalid Likert response: {value!r}. Must be integer 1..5.")
    return 6 - value


def normalise_score(raw_score: float) -> float:
    return round(((raw_score - 1.0) / 4.0) * 100.0, 2)


def score_mini_ipip(answers: Dict[str, int]) -> Dict[str, float]:
    """
    Validate all 12 Mini-IPIP items and compute raw (1..5) and normalised (0..100) scores
    for Extraversion (E), Agreeableness (A), and Intellect/Imagination (O).
    """
    required_keys = [f"q{i}" for i in range(1, 13)]
    cleaned: Dict[str, int] = {}
    for key in required_keys:
        if key not in answers or answers[key] is None:
            raise ValueError(f"Missing required response for {key}.")
        val = answers[key]
        if isinstance(val, bool) or not isinstance(val, int) or val < 1 or val > 5:
            raise ValueError(f"Invalid response for {key}: {val!r}. Must be an integer between 1 and 5.")
        cleaned[key] = val

    e_raw = round((cleaned["q1"] + reverse_score(cleaned["q4"]) + cleaned["q7"] + reverse_score(cleaned["q10"])) / 4.0, 2)
    a_raw = round((cleaned["q2"] + reverse_score(cleaned["q5"]) + cleaned["q8"] + reverse_score(cleaned["q11"])) / 4.0, 2)
    o_raw = round((cleaned["q3"] + reverse_score(cleaned["q6"]) + reverse_score(cleaned["q9"]) + reverse_score(cleaned["q12"])) / 4.0, 2)

    return {
        "extraversion_raw": e_raw,
        "agreeableness_raw": a_raw,
        "intellect_raw": o_raw,
        "extraversion_norm": normalise_score(e_raw),
        "agreeableness_norm": normalise_score(a_raw),
        "intellect_norm": normalise_score(o_raw),
    }


def classify_archetype(
    e_norm: float,
    a_norm: float,
    o_norm: float,
    preferences: Optional[Dict[str, Optional[str]]] = None,
) -> Tuple[str, str]:
    """
    Deterministic, transparent rule-based archetype classifier over the 8 event archetypes.
    Returns (archetype_name, rule_explanation).
    """
    prefs = preferences or {}
    depth = prefs.get("conversation_depth")
    initiation = prefs.get("initiation_style")
    pace = prefs.get("conversation_pace")
    partner_pref = prefs.get("partner_preference")
    goal = prefs.get("event_goal")

    # Rule 1: The Social Butterfly
    if e_norm >= 62.5 and (depth in ("lighthearted", "mix", None) and (initiation == "initiate" or e_norm >= 75.0)):
        return (
            "The Social Butterfly",
            f"Rule matched: Extraversion ({e_norm:.0f}%) >= 62.5% with energetic/initiating conversation style.",
        )

    # Rule 2: The Deep Thinker
    if o_norm >= 62.5 and (depth == "deep" or (e_norm < 55.0 and o_norm >= 62.5)):
        return (
            "The Deep Thinker",
            f"Rule matched: Intellect/Imagination ({o_norm:.0f}%) >= 62.5% paired with deep or reflective conversation preference.",
        )

    # Rule 3: The Explorer
    if o_norm >= 62.5 and (partner_pref == "different" or goal == "new_perspectives"):
        return (
            "The Explorer",
            f"Rule matched: Intellect/Imagination ({o_norm:.0f}%) >= 62.5% with curiosity for different perspectives.",
        )

    # Rule 4: The Empath
    if a_norm >= 68.75 and a_norm >= e_norm and a_norm >= o_norm:
        return (
            "The Empath",
            f"Rule matched: Agreeableness ({a_norm:.0f}%) >= 68.75% and is your highest trait score.",
        )

    # Rule 5: The Observer
    if e_norm < 50.0 and initiation == "prefer_other":
        return (
            "The Observer",
            f"Rule matched: Extraversion ({e_norm:.0f}%) < 50% and preference for letting your partner initiate.",
        )

    # Rule 6: The Connector
    if e_norm >= 55.0 and a_norm >= 55.0 and (goal in ("new_friendships", "professional_networking") or initiation == "initiate"):
        return (
            "The Connector",
            f"Rule matched: Extraversion ({e_norm:.0f}%) >= 55% and Agreeableness ({a_norm:.0f}%) >= 55% oriented toward connection goals.",
        )

    # Rule 7: The Adventurer
    if e_norm >= 55.0 and o_norm >= 55.0 and (goal in ("comfort_zone", "having_fun") or pace == "fast"):
        return (
            "The Adventurer",
            f"Rule matched: Extraversion ({e_norm:.0f}%) >= 55% and Intellect/Imagination ({o_norm:.0f}%) >= 55% with upbeat pace or comfort-zone goal.",
        )

    # Fallback deterministic tie-breakers when preferences aren't yet filled or scores are balanced
    if 37.5 <= e_norm <= 62.5 and 37.5 <= a_norm <= 62.5 and 37.5 <= o_norm <= 62.5:
        return (
            "The Chameleon",
            "Rule matched: Balanced trait profile (all three scores within 37.5%–62.5%) indicating high adaptability.",
        )

    if e_norm >= 70.0 and o_norm >= 62.5:
        return (
            "The Adventurer",
            f"Rule matched: High Extraversion ({e_norm:.0f}%) and Intellect/Imagination ({o_norm:.0f}%).",
        )
    if e_norm >= 62.5 and a_norm >= 62.5:
        return (
            "The Connector",
            f"Rule matched: High Extraversion ({e_norm:.0f}%) and Agreeableness ({a_norm:.0f}%).",
        )
    if o_norm >= 62.5:
        return (
            "The Explorer",
            f"Rule matched: High Intellect/Imagination ({o_norm:.0f}%).",
        )
    if e_norm < 45.0:
        return (
            "The Observer",
            f"Rule matched: Lower Extraversion ({e_norm:.0f}%) favouring calm, thoughtful one-on-one exchanges.",
        )

    return (
        "The Chameleon",
        "Rule matched: Versatile mix of trait scores and flexible conversation preferences.",
    )


def get_archetype_details(archetype_name: str) -> Dict[str, object]:
    return ARCHETYPES.get(archetype_name, ARCHETYPES["The Chameleon"])

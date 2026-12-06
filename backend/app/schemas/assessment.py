from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class PersonalityResponsesRequest(BaseModel):
    # Exact 12 Mini-IPIP items; integers 1..5 only; missing/null rejected
    q1: int
    q2: int
    q3: int
    q4: int
    q5: int
    q6: int
    q7: int
    q8: int
    q9: int
    q10: int
    q11: int
    q12: int

    @field_validator("q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11", "q12", mode="before")
    @classmethod
    def validate_likert_strict(cls, value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("Each response must be an integer between 1 and 5.")
        if value < 1 or value > 5:
            raise ValueError("Each response must be between 1 and 5.")
        return value


class SocialPreferencesRequest(BaseModel):
    conversation_depth: Literal["lighthearted", "deep", "mix"]
    initiation_style: Literal["initiate", "prefer_other", "depends"]
    conversation_pace: Literal["slow", "fast", "either"]
    partner_preference: Literal["similar", "different", "open"]
    event_goal: Literal[
        "new_friendships",
        "professional_networking",
        "new_perspectives",
        "comfort_zone",
        "having_fun",
    ]
    different_energy_openness: Literal["yes", "no_preference", "prefer_similar"]
    talk_for_hours_topic: Optional[str] = Field(default=None, max_length=250)
    avoid_known_people: Literal["yes", "no_preference"]
    private_organiser_note: Optional[str] = Field(default=None, max_length=500)
    # Optional fun questions (never used for personality inference or shared without permission)
    bucket_list: Optional[str] = Field(default=None, max_length=250)
    unpopular_opinion: Optional[str] = Field(default=None, max_length=250)
    surprising_fact: Optional[str] = Field(default=None, max_length=250)
    three_words: Optional[str] = Field(default=None, max_length=120)


class InterestsSelectionRequest(BaseModel):
    interest_slugs: List[str] = Field(..., min_length=3, max_length=3)

    @field_validator("interest_slugs")
    @classmethod
    def must_be_three_unique(cls, slugs: List[str]) -> List[str]:
        unique = list(dict.fromkeys(s.strip() for s in slugs if s.strip()))
        if len(unique) != 3:
            raise ValueError("Please select exactly three distinct interests.")
        return unique


class TraitScore(BaseModel):
    key: str
    label: str
    raw_score: float
    normalised_score: float


class PersonalityResultsResponse(BaseModel):
    participant_code: str
    preferred_name: str
    profile_mode: Literal["personality", "interests_only"]
    computed_archetype: str
    displayed_archetype: Optional[str]
    archetype_hidden: bool
    archetype_description: str
    archetype_rule_explanation: str
    traits: List[TraitScore] = Field(default_factory=list)
    conversation_preferences: Optional[Dict[str, Optional[str]]] = None
    selected_interests: List[str] = Field(default_factory=list)
    conversation_strengths: List[str] = Field(default_factory=list)
    disclaimer: str
    subscale_note: str

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class CompatibilityWeights(BaseModel):
    interests: float = Field(default=35.0, ge=0, le=100)
    conversation: float = Field(default=30.0, ge=0, le=100)
    personality: float = Field(default=20.0, ge=0, le=100)
    goals: float = Field(default=15.0, ge=0, le=100)

    def total(self) -> float:
        return round(self.interests + self.conversation + self.personality + self.goals, 4)


class RoundCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    round_type: Literal["comfort", "unexpected", "circle", "custom"] = "custom"
    table_capacity: int = Field(default=2, ge=2, le=8)
    duration_minutes: int = Field(default=20, ge=5, le=120)
    allow_repeat_matches: bool = False
    weights: CompatibilityWeights = Field(default_factory=CompatibilityWeights)


class RoundUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    table_capacity: Optional[int] = Field(default=None, ge=2, le=8)
    duration_minutes: Optional[int] = Field(default=None, ge=5, le=120)
    allow_repeat_matches: Optional[bool] = None
    weights: Optional[CompatibilityWeights] = None


class GenerateMatchesRequest(BaseModel):
    weights: Optional[CompatibilityWeights] = None
    preview_only: bool = False
    allow_repeat_matches: Optional[bool] = None


class ManualSwapRequest(BaseModel):
    # Either swap two participants across two matches, or add an unmatched participant to an existing match (triad)
    action: Literal["swap", "add_to_group", "create_pair"] = "swap"
    participant_a_id: str
    participant_b_id: Optional[str] = None
    target_match_id: Optional[str] = None


class AssistanceRequestCreate(BaseModel):
    round_id: Optional[str] = None
    request_type: Literal["assistance", "reassignment"]
    message: Optional[str] = Field(default=None, max_length=500)


class ContactConsentRequest(BaseModel):
    consented: bool
    shared_contact: Optional[str] = Field(default=None, max_length=160)


class ExclusionCreateRequest(BaseModel):
    participant_a_id: str
    participant_b_id: str
    reason: Optional[str] = Field(default=None, max_length=250)
    source: Literal["organiser", "participant_request"] = "organiser"

    @field_validator("participant_b_id")
    @classmethod
    def not_same(cls, v: str, info: Any) -> str:
        if "participant_a_id" in info.data and v == info.data["participant_a_id"]:
            raise ValueError("Cannot exclude a participant from themselves.")
        return v

from typing import Optional
from pydantic import BaseModel, Field


class FeedbackCreateRequest(BaseModel):
    comfort_rating: int = Field(..., ge=1, le=5)
    conversation_quality_rating: int = Field(..., ge=1, le=5)
    shared_interests_relevance: int = Field(..., ge=1, le=5)
    favourite_round_id: Optional[str] = None
    made_meaningful_connection: bool
    would_attend_again: bool
    suggestions: Optional[str] = Field(default=None, max_length=1000)

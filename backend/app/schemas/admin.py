from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class AdminParticipantUpdateRequest(BaseModel):
    checked_in: Optional[bool] = None
    status: Optional[Literal["registered", "assessed", "checked_in", "withdrawn"]] = None
    preferred_name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    organisation: Optional[str] = Field(default=None, max_length=140)
    preferred_languages: Optional[List[str]] = Field(default=None, min_length=1, max_length=10)
    private_organiser_note: Optional[str] = Field(default=None, max_length=500)

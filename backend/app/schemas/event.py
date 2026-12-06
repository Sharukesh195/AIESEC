from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EventPublicResponse(BaseModel):
    id: str
    slug: str
    name: str
    subtitle: str
    headline: str
    supporting_text: str
    venue_name: str
    venue_address: str
    event_date: str
    capacity: int
    round_duration_minutes: int
    raw_response_retention_days: int
    privacy_notice_version: str
    code_of_conduct_version: str
    branding_config: Dict[str, Any] = Field(default_factory=dict)


class EventUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    subtitle: Optional[str] = Field(default=None, max_length=160)
    headline: Optional[str] = Field(default=None, max_length=200)
    supporting_text: Optional[str] = Field(default=None, max_length=300)
    venue_name: Optional[str] = Field(default=None, max_length=200)
    venue_address: Optional[str] = Field(default=None, max_length=300)
    event_date: Optional[str] = Field(default=None, max_length=120)
    capacity: Optional[int] = Field(default=None, ge=2, le=500)
    round_duration_minutes: Optional[int] = Field(default=None, ge=5, le=120)
    raw_response_retention_days: Optional[int] = Field(default=None, ge=1, le=365)


class InterestItem(BaseModel):
    id: str
    slug: str
    label: str
    icon_name: str
    sort_order: int

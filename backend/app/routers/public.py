from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.db import get_repo
from app.schemas.event import EventPublicResponse, InterestItem

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/health")
def health_check(settings: Settings = Depends(get_settings)):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    return {
        "status": "ok",
        "database_backend": settings.database_backend,
        "event_slug": event["slug"],
    }


@router.get("/event", response_model=EventPublicResponse)
def get_public_event(settings: Settings = Depends(get_settings)):
    repo = get_repo()
    return repo.get_active_event(settings.default_event_slug)


@router.get("/interests", response_model=list[InterestItem])
def get_interests():
    repo = get_repo()
    return repo.list_interests()


@router.get("/rounds/public")
def get_public_rounds(settings: Settings = Depends(get_settings)):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    rounds = repo.list_rounds(event["id"])
    return [
        {
            "id": r["id"],
            "round_number": r["round_number"],
            "name": r["name"],
            "round_type": r["round_type"],
            "duration_minutes": r["duration_minutes"],
            "status": r["status"],
        }
        for r in rounds
    ]

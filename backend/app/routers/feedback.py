from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import AuthenticatedUser, get_current_user
from app.config import Settings, get_settings
from app.db import get_repo
from app.schemas.feedback import FeedbackCreateRequest

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant registration not found.")

    saved = repo.upsert_feedback(event["id"], participant["id"], payload.model_dump())
    return saved

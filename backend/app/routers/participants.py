from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import AuthenticatedUser, get_current_user
from app.config import Settings, get_settings
from app.db import get_repo
from app.schemas.participant import (
    ParticipantRegisterRequest,
    ParticipantSummaryResponse,
    ParticipantUpdateRequest,
)
from app.services.audit import record_audit
from app.services.participant_builder import build_participant_summary
from app.services.personality import VALID_ARCHETYPE_NAMES

router = APIRouter(prefix="/api/participants", tags=["participants"])


@router.post("/register", response_model=ParticipantSummaryResponse, status_code=status.HTTP_201_CREATED)
def register_participant(
    payload: ParticipantRegisterRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)

    existing = repo.get_participant_by_user(event["id"], user.user_id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are already registered for this event.",
        )

    # Check duplicate email across active registrations
    for p in repo.list_participants(event["id"]):
        if p["email"].strip().lower() == payload.email.strip().lower() and p["status"] != "deleted":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A registration with this email address already exists.",
            )

    verified_email = user.email.strip() if user.email else str(payload.email).strip()
    try:
        created = repo.create_participant(
            payload={
                "event_id": event["id"],
                "user_id": user.user_id,
                "full_name": payload.full_name.strip(),
                "preferred_name": payload.preferred_name.strip(),
                "email": verified_email,
                "is_18_plus": payload.is_18_plus,
                "organisation": payload.organisation.strip() if payload.organisation else None,
                "preferred_languages": payload.preferred_languages,
                "companion_emails": [e for e in payload.companion_emails if e != verified_email.lower()],
            },
            consents={
                "code_of_conduct_accepted": payload.code_of_conduct_accepted,
                "consent_personality_profiling": payload.consent_personality_profiling,
                "consent_share_interests": payload.consent_share_interests,
                "privacy_notice_version": event["privacy_notice_version"],
            },
        )
    except Exception as exc:
        if "unique" in str(exc).lower():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate registration detected.")
        raise

    # If participant opts out of personality profiling, create an initial interests-only profile record
    if not payload.consent_personality_profiling:
        repo.upsert_personality_profile(
            created["id"],
            {
                "profile_mode": "interests_only",
                "computed_archetype": "Interests-Driven Explorer",
                "displayed_archetype": "Interests-Driven Explorer",
                "archetype_hidden": False,
            },
        )

    return build_participant_summary(repo, created)


@router.get("/me")
def get_my_registration(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        return {"registered": False, "role": user.role, "participant": None}
    summary = build_participant_summary(repo, participant)
    return {"registered": True, "role": user.role, "participant": summary}


@router.patch("/me", response_model=ParticipantSummaryResponse)
def update_my_registration(
    payload: ParticipantUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant registration not found.")

    part_updates = {}
    if payload.preferred_name is not None:
        part_updates["preferred_name"] = payload.preferred_name.strip()
    if payload.organisation is not None:
        part_updates["organisation"] = payload.organisation.strip() or None
    if payload.preferred_languages is not None:
        part_updates["preferred_languages"] = payload.preferred_languages
    if payload.companion_emails is not None:
        own_email = str(participant["email"]).strip().lower()
        part_updates["companion_emails"] = [e for e in payload.companion_emails if e != own_email]

    if part_updates:
        participant = repo.update_participant(participant["id"], part_updates)

    consent_updates = {}
    if payload.consent_share_interests is not None:
        consent_updates["consent_share_interests"] = payload.consent_share_interests
    if payload.consent_personality_profiling is not None:
        consent_updates["consent_personality_profiling"] = payload.consent_personality_profiling
    if consent_updates:
        repo.update_consents(participant["id"], consent_updates)

    if payload.displayed_archetype is not None or payload.archetype_hidden is not None:
        profile = repo.get_personality_profile(participant["id"])
        if profile:
            if payload.displayed_archetype is not None and payload.displayed_archetype not in VALID_ARCHETYPE_NAMES:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid archetype choice.")
            repo.upsert_personality_profile(
                participant["id"],
                {
                    **profile,
                    "displayed_archetype": payload.displayed_archetype
                    if payload.displayed_archetype is not None
                    else profile.get("displayed_archetype"),
                    "archetype_hidden": payload.archetype_hidden
                    if payload.archetype_hidden is not None
                    else profile.get("archetype_hidden", False),
                },
            )

    return build_participant_summary(repo, participant)


@router.delete("/me")
def delete_my_data(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant registration not found.")

    pid = participant["id"]
    code = participant["participant_code"]
    repo.delete_participant_data(pid)
    record_audit(
        repo,
        event_id=event["id"],
        actor_user_id=user.user_id,
        action="participant_self_delete",
        target_type="participant",
        target_id=pid,
        metadata={"participant_code": code},
    )
    return {"deleted": True, "participant_code": code}

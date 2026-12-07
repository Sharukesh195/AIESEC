from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import AuthenticatedUser, get_current_user
from app.config import Settings, get_settings
from app.db import get_repo
from app.schemas.matching import AssistanceRequestCreate, ContactConsentRequest

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("/current")
def get_my_published_matches(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant registration not found.")

    my_consents = repo.get_consents(participant["id"]) or {}
    my_interests = {i["label"] for i in repo.get_participant_interests(participant["id"])}
    published_matches = repo.get_participant_matches(participant["id"])

    if not published_matches:
        return {
            "status_message": "Your connection is waiting to be discovered.",
            "matches": [],
        }
    if not participant["checked_in"]:
        # Tables can be made before arrival, but tablemates' names stay hidden from anyone who hasn't come
        return {
            "status_message": "Check in at the welcome desk to see your table.",
            "matches": [],
        }

    formatted = []
    for m in published_matches:
        peers_out = []
        contact_consents = {c["participant_id"]: c for c in repo.get_contact_consents_for_match(m["id"])}
        my_contact_consent = contact_consents.get(participant["id"], {})
        all_consented_contact = (
            bool(my_contact_consent.get("consented"))
            and len(m["peer_ids"]) > 0
            and all(bool(contact_consents.get(pid, {}).get("consented")) for pid in m["peer_ids"])
        )

        for peer_id in m["peer_ids"]:
            peer = repo.get_participant_by_id(peer_id)
            if not peer:
                continue
            peer_consents = repo.get_consents(peer_id) or {}
            peer_profile = repo.get_personality_profile(peer_id)
            peer_interests = {i["label"] for i in repo.get_participant_interests(peer_id)}

            # Only share common interests when BOTH participants consented to sharing interests
            shared_approved = (
                sorted(my_interests & peer_interests)
                if (my_consents.get("consent_share_interests") and peer_consents.get("consent_share_interests"))
                else []
            )
            displayed_archetype = None
            if peer_profile and not peer_profile.get("archetype_hidden"):
                displayed_archetype = peer_profile.get("displayed_archetype")

            peer_contact = None
            if all_consented_contact:
                peer_cc = contact_consents.get(peer_id, {})
                peer_contact = peer_cc.get("shared_contact") or peer["email"]

            peers_out.append(
                {
                    "preferred_name": peer["preferred_name"],
                    "archetype": displayed_archetype,
                    "shared_interests": shared_approved,
                    "mutual_contact": peer_contact,
                }
            )

        # Explicitly omit internal compatibility_score and score_breakdown
        formatted.append(
            {
                "match_id": m["id"],
                "round_id": m["round_id"],
                "round_number": m["round_number"],
                "round_name": m["round_name"],
                "round_type": m["round_type"],
                "duration_minutes": m["duration_minutes"],
                "table_number": m["table_number"],
                "table_label": m["table_label"],
                "partners": peers_out,
                "explanation": m["explanation_template"],
                "conversation_starters": m["conversation_starters"],
                "my_contact_consented": bool(my_contact_consent.get("consented", False)),
                "mutual_contact_unlocked": all_consented_contact,
            }
        )

    return {
        "status_message": "Matches published!",
        "matches": formatted,
    }


@router.post("/assistance", status_code=status.HTTP_201_CREATED)
def request_assistance(
    payload: AssistanceRequestCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant registration not found.")

    created = repo.create_assistance_request(
        {
            "participant_id": participant["id"],
            "round_id": payload.round_id,
            "request_type": payload.request_type,
            "message": payload.message,
        }
    )
    return created


@router.post("/{match_id}/contact-consent")
def update_match_contact_consent(
    match_id: str,
    payload: ContactConsentRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant registration not found.")

    my_matches = repo.get_participant_matches(participant["id"])
    if not any(m["id"] == match_id for m in my_matches):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not a member of this published match.")

    record = repo.upsert_contact_consent(
        match_assignment_id=match_id,
        participant_id=participant["id"],
        consented=payload.consented,
        shared_contact=payload.shared_contact.strip() if payload.shared_contact else participant["email"],
    )
    return record

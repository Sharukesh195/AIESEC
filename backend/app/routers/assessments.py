from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import AuthenticatedUser, get_current_user
from app.config import Settings, get_settings
from app.db import get_repo
from app.schemas.assessment import (
    InterestsSelectionRequest,
    PersonalityResponsesRequest,
    PersonalityResultsResponse,
    SocialPreferencesRequest,
    TraitScore,
)
from app.services.personality import (
    DISCLAIMER,
    MINI_IPIP_ITEMS,
    SUBSCALE_NOTE,
    classify_archetype,
    get_archetype_details,
    score_mini_ipip,
)

router = APIRouter(prefix="/api/assessments", tags=["assessments"])


def _maybe_mark_assessed(repo, participant: dict) -> None:
    consents = repo.get_consents(participant["id"]) or {}
    prefs = repo.get_preferences(participant["id"])
    interests = repo.get_participant_interests(participant["id"])
    profile = repo.get_personality_profile(participant["id"])

    needs_personality = bool(consents.get("consent_personality_profiling", False))
    personality_done = (not needs_personality) or (profile is not None and profile.get("profile_mode") == "personality")
    if prefs is not None and len(interests) == 3 and personality_done:
        if participant["status"] == "registered":
            repo.update_participant(participant["id"], {"status": "assessed"})


@router.get("/questions")
def get_mini_ipip_questions():
    # Do NOT include which personality trait each item measures while participant is completing it
    return [{"id": item["id"], "text": item["text"]} for item in MINI_IPIP_ITEMS]


@router.post("/personality")
def submit_personality_responses(
    payload: PersonalityResponsesRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complete registration first.")

    consents = repo.get_consents(participant["id"]) or {}
    if not consents.get("consent_personality_profiling"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Personality profiling consent was not granted.",
        )

    answers = payload.model_dump()
    try:
        scores = score_mini_ipip(answers)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    prefs = repo.get_preferences(participant["id"])
    archetype, _ = classify_archetype(
        scores["extraversion_norm"],
        scores["agreeableness_norm"],
        scores["intellect_norm"],
        preferences=prefs,
    )

    repo.upsert_personality_responses(
        participant["id"],
        answers,
        retention_days=event.get("raw_response_retention_days", settings.raw_response_retention_days),
    )
    existing_profile = repo.get_personality_profile(participant["id"])
    repo.upsert_personality_profile(
        participant["id"],
        {
            "profile_mode": "personality",
            "extraversion_raw": scores["extraversion_raw"],
            "agreeableness_raw": scores["agreeableness_raw"],
            "intellect_raw": scores["intellect_raw"],
            "extraversion_norm": scores["extraversion_norm"],
            "agreeableness_norm": scores["agreeableness_norm"],
            "intellect_norm": scores["intellect_norm"],
            "computed_archetype": archetype,
            "displayed_archetype": (
                existing_profile.get("displayed_archetype")
                if existing_profile and existing_profile.get("displayed_archetype") not in (None, "Interests-Driven Explorer")
                else archetype
            ),
            "archetype_hidden": existing_profile.get("archetype_hidden", False) if existing_profile else False,
        },
    )
    _maybe_mark_assessed(repo, participant)
    return {"saved": True, "computed_archetype": archetype}


@router.post("/preferences")
def submit_social_preferences(
    payload: SocialPreferencesRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complete registration first.")

    prefs = repo.upsert_preferences(participant["id"], payload.model_dump())
    consents = repo.get_consents(participant["id"]) or {}
    profile = repo.get_personality_profile(participant["id"])

    if consents.get("consent_personality_profiling") and profile and profile.get("profile_mode") == "personality":
        archetype, _ = classify_archetype(
            float(profile["extraversion_norm"]),
            float(profile["agreeableness_norm"]),
            float(profile["intellect_norm"]),
            preferences=prefs,
        )
        repo.upsert_personality_profile(
            participant["id"],
            {
                **profile,
                "computed_archetype": archetype,
                "displayed_archetype": profile.get("displayed_archetype") or archetype,
            },
        )
    elif not consents.get("consent_personality_profiling"):
        repo.upsert_personality_profile(
            participant["id"],
            {
                "profile_mode": "interests_only",
                "computed_archetype": "Interests-Driven Explorer",
                "displayed_archetype": "Interests-Driven Explorer",
                "archetype_hidden": False,
            },
        )

    _maybe_mark_assessed(repo, participant)
    return {"saved": True}


@router.post("/interests")
def submit_interests(
    payload: InterestsSelectionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complete registration first.")

    try:
        items = repo.set_participant_interests(participant["id"], payload.interest_slugs)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    _maybe_mark_assessed(repo, participant)
    return {"saved": True, "interests": items}


@router.get("/results", response_model=PersonalityResultsResponse)
def get_my_results(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_user(event["id"], user.user_id)
    if not participant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant registration not found.")

    profile = repo.get_personality_profile(participant["id"])
    prefs = repo.get_preferences(participant["id"])
    interests = repo.get_participant_interests(participant["id"])

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complete your assessment to view results.")

    mode = profile["profile_mode"]
    traits = []
    rule_explanation = "Matched via selected interests and conversation style (personality profiling opted out)."
    computed_arch = profile["computed_archetype"]

    if mode == "personality" and profile.get("extraversion_raw") is not None:
        e_norm = float(profile["extraversion_norm"])
        a_norm = float(profile["agreeableness_norm"])
        o_norm = float(profile["intellect_norm"])
        computed_arch, rule_explanation = classify_archetype(e_norm, a_norm, o_norm, preferences=prefs)
        traits = [
            TraitScore(key="extraversion", label="Extraversion", raw_score=float(profile["extraversion_raw"]), normalised_score=e_norm),
            TraitScore(key="agreeableness", label="Agreeableness", raw_score=float(profile["agreeableness_raw"]), normalised_score=a_norm),
            TraitScore(key="intellect", label="Intellect / Imagination", raw_score=float(profile["intellect_raw"]), normalised_score=o_norm),
        ]

    displayed = None if profile.get("archetype_hidden") else (profile.get("displayed_archetype") or computed_arch)
    details = get_archetype_details(displayed or computed_arch)

    pref_summary = None
    if prefs:
        pref_summary = {
            "conversation_depth": prefs.get("conversation_depth"),
            "initiation_style": prefs.get("initiation_style"),
            "conversation_pace": prefs.get("conversation_pace"),
            "partner_preference": prefs.get("partner_preference"),
            "event_goal": prefs.get("event_goal"),
            "different_energy_openness": prefs.get("different_energy_openness"),
            "talk_for_hours_topic": prefs.get("talk_for_hours_topic"),
        }

    return PersonalityResultsResponse(
        participant_code=participant["participant_code"],
        preferred_name=participant["preferred_name"],
        profile_mode=mode,
        computed_archetype=computed_arch,
        displayed_archetype=displayed,
        archetype_hidden=bool(profile.get("archetype_hidden", False)),
        archetype_description=str(details["description"]),
        archetype_rule_explanation=rule_explanation,
        traits=traits,
        conversation_preferences=pref_summary,
        selected_interests=[i["label"] for i in interests],
        conversation_strengths=list(details["strengths"]),  # type: ignore[arg-type]
        disclaimer=DISCLAIMER,
        subscale_note=SUBSCALE_NOTE,
    )

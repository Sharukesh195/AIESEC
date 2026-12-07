"""
Helper functions to hydrate MatchableParticipant records and participant summaries
from the repository without duplicating logic across routers.
"""
from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

from app.schemas.participant import ParticipantSummaryResponse
from app.services.compatibility import MatchableParticipant
from app.services.matcher import canonical_pair


def build_participant_summary(repo: Any, p: Dict[str, Any]) -> ParticipantSummaryResponse:
    consents = repo.get_consents(p["id"]) or {}
    profile = repo.get_personality_profile(p["id"])
    prefs = repo.get_preferences(p["id"])
    interests = repo.get_participant_interests(p["id"])
    return ParticipantSummaryResponse(
        id=p["id"],
        event_id=p["event_id"],
        participant_code=p["participant_code"],
        full_name=p["full_name"],
        preferred_name=p["preferred_name"],
        email=p["email"],
        is_18_plus=p["is_18_plus"],
        organisation=p.get("organisation"),
        preferred_languages=p["preferred_languages"],
        status=p["status"],
        checked_in=p["checked_in"],
        consent_personality_profiling=bool(consents.get("consent_personality_profiling", False)),
        consent_share_interests=bool(consents.get("consent_share_interests", False)),
        consent_contact_sharing=bool(consents.get("consent_contact_sharing", False)),
        has_personality_profile=profile is not None and profile.get("profile_mode") == "personality",
        has_preferences=prefs is not None,
        has_interests=len(interests) == 3,
        selected_interests=[i["slug"] for i in interests],
        companion_emails=list(p.get("companion_emails") or []),
        created_at=p["created_at"],
    )


def load_matchable_participants(repo: Any, event_id: str) -> List[MatchableParticipant]:
    raw_participants = repo.list_participants(event_id)
    out: List[MatchableParticipant] = []
    for p in raw_participants:
        pid = p["id"]
        consents = repo.get_consents(pid) or {}
        profile = repo.get_personality_profile(pid)
        prefs = repo.get_preferences(pid)
        interests = repo.get_participant_interests(pid)

        # Require preferences & interests to participate in matching (or provide safe defaults only if checked in?)
        # Wait: participants who haven't completed preferences/interests are not ready unless completed
        if prefs is None or len(interests) == 0:
            continue

        has_pers = (
            profile is not None
            and profile.get("profile_mode") == "personality"
            and profile.get("extraversion_raw") is not None
        )
        out.append(
            MatchableParticipant(
                id=pid,
                participant_code=p["participant_code"],
                preferred_name=p["preferred_name"],
                languages={l.strip() for l in p["preferred_languages"]},
                interests=[i["label"] for i in interests],
                interest_slugs={i["slug"] for i in interests},
                consent_share_interests=bool(consents.get("consent_share_interests", False)),
                has_personality=has_pers,
                extraversion_raw=float(profile["extraversion_raw"]) if has_pers else None,
                agreeableness_raw=float(profile["agreeableness_raw"]) if has_pers else None,
                intellect_raw=float(profile["intellect_raw"]) if has_pers else None,
                conversation_depth=prefs["conversation_depth"],
                initiation_style=prefs["initiation_style"],
                conversation_pace=prefs["conversation_pace"],
                partner_preference=prefs["partner_preference"],
                event_goal=prefs["event_goal"],
                different_energy_openness=prefs["different_energy_openness"],
                talk_for_hours_topic=prefs.get("talk_for_hours_topic"),
                checked_in=bool(p["checked_in"]),
                status=p["status"],
            )
        )
    return out


def collect_prior_pairs(repo: Any, event_id: str, current_round_number: int) -> Set[Tuple[str, str]]:
    prior: Set[Tuple[str, str]] = set()
    rounds = repo.list_rounds(event_id)
    for rnd in rounds:
        if rnd["round_number"] >= current_round_number:
            continue
        for match in repo.get_round_matches(rnd["id"]):
            mids = match.get("member_ids", [])
            for i in range(len(mids)):
                for j in range(i + 1, len(mids)):
                    prior.add(canonical_pair(mids[i], mids[j]))
    return prior

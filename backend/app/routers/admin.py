from __future__ import annotations

import threading
from collections import Counter
from typing import Any, Dict, List, Optional, Set, Tuple

from dataclasses import replace as dc_replace

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import AuthenticatedUser, require_organiser
from app.config import Settings, get_settings
from app.db import get_repo, utc_now_iso
from app.schemas.admin import AdminParticipantUpdateRequest
from app.schemas.event import EventUpdateRequest
from app.schemas.matching import (
    CompatibilityWeights,
    ExclusionCreateRequest,
    GenerateMatchesRequest,
    ManualSwapRequest,
    RoundCreateRequest,
    RoundUpdateRequest,
)
from app.services.audit import record_audit
from app.services.exports import export_participants_csv, export_round_tables_csv
from app.services.seating import companion_exclusions, generate_fixed_tables, unknown_companion_emails
from app.services.matcher import (
    canonical_pair,
    generate_pairwise_matching,
    score_group_members,
    validate_group_constraints,
)
from app.services.participant_builder import collect_prior_pairs, load_matchable_participants
from app.services.privacy import purge_expired_personality_responses

router = APIRouter(prefix="/api/admin", tags=["admin"])

_round_locks_guard = threading.Lock()
_round_locks: Dict[str, threading.Lock] = {}


def _get_round_lock(round_id: str) -> threading.Lock:
    with _round_locks_guard:
        if round_id not in _round_locks:
            _round_locks[round_id] = threading.Lock()
        return _round_locks[round_id]


def _validate_weights_sum_100(weights: CompatibilityWeights) -> Dict[str, float]:
    total = weights.total()
    if abs(total - 100.0) > 1e-4:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Compatibility weights must total 100 (currently {total}).",
        )
    return weights.model_dump()


def _excluded_set(repo: Any, event_id: str) -> Set[Tuple[str, str]]:
    return {
        canonical_pair(e["participant_a_id"], e["participant_b_id"])
        for e in repo.list_exclusions(event_id)
        if e.get("is_active", True)
    }


@router.get("/overview")
def get_admin_overview(
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participants = repo.list_participants(event["id"])
    rounds = repo.list_rounds(event["id"])
    assistance = repo.list_assistance_requests(event["id"])

    active = [p for p in participants if p["status"] != "deleted"]
    withdrawn = [p for p in active if p["status"] == "withdrawn"]
    checked_in = [p for p in active if p["checked_in"] and p["status"] != "withdrawn"]
    absent = [p for p in active if not p["checked_in"] and p["status"] != "withdrawn"]

    completed_q = 0
    trait_e: List[float] = []
    trait_a: List[float] = []
    trait_o: List[float] = []
    interest_counts: Counter[str] = Counter()
    depth_counts: Counter[str] = Counter()
    pace_counts: Counter[str] = Counter()
    goal_counts: Counter[str] = Counter()

    for p in active:
        pid = p["id"]
        prefs = repo.get_preferences(pid)
        ints = repo.get_participant_interests(pid)
        prof = repo.get_personality_profile(pid)
        if prefs and len(ints) == 3:
            completed_q += 1
        if prefs:
            depth_counts[prefs["conversation_depth"]] += 1
            pace_counts[prefs["conversation_pace"]] += 1
            goal_counts[prefs["event_goal"]] += 1
        for i in ints:
            interest_counts[i["label"]] += 1
        if prof and prof.get("profile_mode") == "personality" and prof.get("extraversion_norm") is not None:
            trait_e.append(float(prof["extraversion_norm"]))
            trait_a.append(float(prof["agreeableness_norm"]))
            trait_o.append(float(prof["intellect_norm"]))

    # Current active round summary (prefer latest round with matches, else round 1)
    latest_round = rounds[0] if rounds else None
    for r in rounds:
        if repo.get_round_matches(r["id"]):
            latest_round = r

    generated_pairs = 0
    avg_score = 0.0
    matched_member_ids: Set[str] = set()
    if latest_round:
        rm = repo.get_round_matches(latest_round["id"])
        generated_pairs = len(rm)
        scores = [float(m["compatibility_score"]) for m in rm if m.get("compatibility_score") is not None]
        avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
        for m in rm:
            matched_member_ids.update(m.get("member_ids", []))

    awaiting_matching = len([p for p in checked_in if p["id"] not in matched_member_ids])

    return {
        "event": event,
        "metrics": {
            "total_registrations": len(active),
            "completed_questionnaires": completed_q,
            "checked_in": len(checked_in),
            "absent": len(absent),
            "withdrawn": len(withdrawn),
            "awaiting_matching": awaiting_matching,
            "generated_pairs": generated_pairs,
            "available_tables": max(0, (event["capacity"] // 2) - generated_pairs),
            "average_matching_score": avg_score,
            "unmatched_participants": awaiting_matching,
            "open_assistance_requests": len([a for a in assistance if a["status"] == "open"]),
        },
        "trait_averages": {
            "extraversion": round(sum(trait_e) / len(trait_e), 1) if trait_e else 0.0,
            "agreeableness": round(sum(trait_a) / len(trait_a), 1) if trait_a else 0.0,
            "intellect": round(sum(trait_o) / len(trait_o), 1) if trait_o else 0.0,
            "profiled_count": len(trait_e),
        },
        "popular_interests": [{"name": k, "count": v} for k, v in interest_counts.most_common()],
        "conversation_preferences": {
            "depth": [{"name": k, "count": v} for k, v in depth_counts.items()],
            "pace": [{"name": k, "count": v} for k, v in pace_counts.items()],
            "goals": [{"name": k, "count": v} for k, v in goal_counts.items()],
        },
        "assistance_requests": assistance,
    }


@router.patch("/event")
def update_event_config(
    payload: EventUpdateRequest,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    updated = repo.update_event(event["id"], payload.model_dump())
    record_audit(repo, event["id"], user.user_id, "update_event", "event", event["id"], payload.model_dump(exclude_none=True))
    return updated


@router.get("/participants")
def list_admin_participants(
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    checked_in: Optional[bool] = None,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participants = repo.list_participants(event["id"])

    out = []
    for p in participants:
        if p["status"] == "deleted":
            continue
        if status_filter and p["status"] != status_filter:
            continue
        if checked_in is not None and bool(p["checked_in"]) != checked_in:
            continue
        if search:
            q = search.strip().lower()
            haystack = f"{p['participant_code']} {p['full_name']} {p['preferred_name']} {p['email']} {p.get('organisation') or ''}".lower()
            if q not in haystack:
                continue

        pid = p["id"]
        consents = repo.get_consents(pid) or {}
        profile = repo.get_personality_profile(pid)
        prefs = repo.get_preferences(pid)
        ints = repo.get_participant_interests(pid)

        out.append(
            {
                **p,
                "consent_personality_profiling": bool(consents.get("consent_personality_profiling", False)),
                "consent_share_interests": bool(consents.get("consent_share_interests", False)),
                "interests": [i["label"] for i in ints],
                "archetype": profile.get("displayed_archetype") if profile else None,
                "profile_mode": profile.get("profile_mode") if profile else None,
                "traits": (
                    {
                        "E": profile.get("extraversion_norm"),
                        "A": profile.get("agreeableness_norm"),
                        "O": profile.get("intellect_norm"),
                    }
                    if profile and profile.get("profile_mode") == "personality"
                    else None
                ),
                "preferences": prefs,
                "questionnaire_complete": prefs is not None and len(ints) == 3,
            }
        )
    return out


@router.patch("/participants/{participant_id}")
def admin_update_participant(
    participant_id: str,
    payload: AdminParticipantUpdateRequest,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_id(participant_id)
    if not participant or participant["event_id"] != event["id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant not found.")

    updates: Dict[str, Any] = {}
    if payload.checked_in is not None:
        updates["checked_in"] = payload.checked_in
        updates["checked_in_at"] = utc_now_iso() if payload.checked_in else None
        if payload.checked_in and participant["status"] in ("registered", "assessed"):
            updates["status"] = "checked_in"
    if payload.status is not None:
        updates["status"] = payload.status
        if payload.status == "withdrawn":
            updates["checked_in"] = False
    if payload.preferred_name is not None:
        updates["preferred_name"] = payload.preferred_name.strip()
    if payload.organisation is not None:
        updates["organisation"] = payload.organisation.strip() or None
    if payload.preferred_languages is not None:
        updates["preferred_languages"] = payload.preferred_languages

    updated = repo.update_participant(participant_id, updates)

    if payload.private_organiser_note is not None:
        prefs = repo.get_preferences(participant_id)
        if prefs:
            repo.upsert_preferences(participant_id, {**prefs, "private_organiser_note": payload.private_organiser_note})

    record_audit(
        repo,
        event["id"],
        user.user_id,
        "admin_update_participant",
        "participant",
        participant_id,
        payload.model_dump(exclude_none=True),
    )
    return updated


@router.delete("/participants/{participant_id}")
def admin_delete_participant(
    participant_id: str,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    participant = repo.get_participant_by_id(participant_id)
    if not participant or participant["event_id"] != event["id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant not found.")

    code = participant["participant_code"]
    repo.delete_participant_data(participant_id)
    record_audit(
        repo,
        event["id"],
        user.user_id,
        "admin_delete_participant",
        "participant",
        participant_id,
        {"participant_code": code},
    )
    return {"deleted": True, "participant_code": code}


@router.get("/exclusions")
def list_exclusions(
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    return repo.list_exclusions(event["id"])


@router.post("/exclusions", status_code=status.HTTP_201_CREATED)
def create_exclusion(
    payload: ExclusionCreateRequest,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    try:
        created = repo.create_exclusion(
            event["id"],
            payload.participant_a_id,
            payload.participant_b_id,
            payload.reason,
            payload.source,
            user.user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    record_audit(
        repo,
        event["id"],
        user.user_id,
        "create_exclusion",
        "pairing_exclusion",
        created["id"],
        {"a": payload.participant_a_id, "b": payload.participant_b_id},
    )
    return created


@router.delete("/exclusions/{exclusion_id}")
def remove_exclusion(
    exclusion_id: str,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    repo.deactivate_exclusion(exclusion_id)
    record_audit(repo, event["id"], user.user_id, "remove_exclusion", "pairing_exclusion", exclusion_id, {})
    return {"removed": True}


@router.get("/rounds")
def list_rounds(
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    return repo.list_rounds(event["id"])


@router.post("/rounds", status_code=status.HTTP_201_CREATED)
def create_round(
    payload: RoundCreateRequest,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    weights = _validate_weights_sum_100(payload.weights)
    created = repo.create_round(
        event["id"],
        {
            "name": payload.name.strip(),
            "round_type": payload.round_type,
            "table_capacity": payload.table_capacity,
            "duration_minutes": payload.duration_minutes,
            "allow_repeat_matches": payload.allow_repeat_matches,
            "weights": weights,
        },
    )
    record_audit(repo, event["id"], user.user_id, "create_round", "event_round", created["id"], {"name": created["name"]})
    return created


@router.patch("/rounds/{round_id}")
def update_round(
    round_id: str,
    payload: RoundUpdateRequest,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    rnd = repo.get_round(round_id)
    if not rnd or rnd["event_id"] != event["id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")
    if rnd["status"] in ("locked", "published"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Locked or published rounds cannot be modified.")

    updates = payload.model_dump(exclude_none=True)
    if payload.weights is not None:
        updates["weights"] = _validate_weights_sum_100(payload.weights)

    updated = repo.update_round(round_id, updates)
    record_audit(repo, event["id"], user.user_id, "update_round", "event_round", round_id, updates)
    return updated


@router.post("/rounds/{round_id}/generate")
def generate_round_matches(
    round_id: str,
    payload: GenerateMatchesRequest,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    lock = _get_round_lock(round_id)
    with lock:
        rnd = repo.get_round(round_id)
        if not rnd or rnd["event_id"] != event["id"]:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")
        if rnd["status"] in ("locked", "published") and not payload.preview_only:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot overwrite matches in a locked or published round. Unpublish or unlock first.",
            )

        weights_dict = rnd["weights"]
        if payload.weights is not None:
            weights_dict = _validate_weights_sum_100(payload.weights)
            if not payload.preview_only:
                repo.update_round(round_id, {"weights": weights_dict})

        allow_repeat = (
            payload.allow_repeat_matches
            if payload.allow_repeat_matches is not None
            else bool(rnd["allow_repeat_matches"])
        )

        matchables = load_matchable_participants(repo, event["id"])
        participant_rows = repo.list_participants(event["id"])
        excluded = _excluded_set(repo, event["id"]) | companion_exclusions(participant_rows)
        prior = collect_prior_pairs(repo, event["id"], rnd["round_number"])

        if _uses_fixed_tables(rnd):
            # Fixed dinner seating: tables stay the same all evening and can be made before check-in
            result = generate_fixed_tables(
                matchables,
                excluded_pairs=excluded | (set() if allow_repeat else prior),
                weights=weights_dict,
                table_size=int(rnd["table_capacity"]),
                require_check_in=settings.seating_requires_check_in,
            )
        else:
            result = generate_pairwise_matching(
                matchables,
                excluded_pairs=excluded,
                prior_pairs=prior,
                weights=weights_dict,
                round_type=rnd["round_type"],
                allow_repeat_matches=allow_repeat,
            )

        result["warnings"] = result.get("warnings", []) + [
            f"{code} listed {email} as a companion, but no guest registered with that email, so they can't be kept apart."
            for code, email in unknown_companion_emails(participant_rows)
        ]

        if payload.preview_only:
            return {"preview_only": True, "round": rnd, **result}

        saved_matches = repo.replace_round_matches(round_id, result["tables"], result["matches"])
        record_audit(
            repo,
            event["id"],
            user.user_id,
            "generate_matches",
            "event_round",
            round_id,
            {"pairs": len(saved_matches), "unmatched": len(result["unmatched"])},
        )
        return {
            "preview_only": False,
            "round": rnd,
            "matches": _hydrate_admin_matches(repo, saved_matches),
            "unmatched": result["unmatched"],
            "eligible_count": result["eligible_count"],
            "warnings": result.get("warnings", []),
        }


def _hydrate_admin_matches(repo: Any, matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    hydrated = []
    for m in matches:
        members = []
        for pid in m.get("member_ids", []):
            p = repo.get_participant_by_id(pid)
            if p:
                members.append(
                    {
                        "id": p["id"],
                        "participant_code": p["participant_code"],
                        "preferred_name": p["preferred_name"],
                        "languages": p["preferred_languages"],
                    }
                )
        hydrated.append({**m, "members": members})
    return hydrated


@router.get("/rounds/{round_id}/matches")
def get_admin_round_matches(
    round_id: str,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    rnd = repo.get_round(round_id)
    if not rnd or rnd["event_id"] != event["id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")

    matches = repo.get_round_matches(round_id)
    matched_ids = {pid for m in matches for pid in m.get("member_ids", [])}
    all_parts = repo.list_participants(event["id"])
    unmatched = [
        {
            "id": p["id"],
            "participant_code": p["participant_code"],
            "preferred_name": p["preferred_name"],
            "languages": p["preferred_languages"],
        }
        for p in all_parts
        if (p["checked_in"] or (_uses_fixed_tables(rnd) and not settings.seating_requires_check_in))
        and p["status"] != "withdrawn"
        and p["status"] != "deleted"
        and p["id"] not in matched_ids
    ]

    return {
        "round": rnd,
        "matches": _hydrate_admin_matches(repo, matches),
        "unmatched": unmatched,
    }


def _uses_fixed_tables(rnd: Dict[str, Any]) -> bool:
    """Circle rounds and rounds of 4+ per table use fixed dinner seating; smaller rounds are pairs."""
    return rnd["round_type"] == "circle" or int(rnd["table_capacity"]) >= 4


def _hard_rule_context(repo: Any, event: Dict[str, Any], rnd: Dict[str, Any], settings: Settings):
    """Guests by id, forbidden pairs, earlier-round pairs and the repeat setting for a round."""
    matchables = load_matchable_participants(repo, event["id"])
    if not settings.seating_requires_check_in and _uses_fixed_tables(rnd):
        # Fixed seating is arranged before arrival, so treat everyone as present
        matchables = [dc_replace(m, checked_in=True) for m in matchables]
    excluded = _excluded_set(repo, event["id"]) | companion_exclusions(repo.list_participants(event["id"]))
    prior = collect_prior_pairs(repo, event["id"], rnd["round_number"])
    return {m.id: m for m in matchables}, excluded, prior, bool(rnd["allow_repeat_matches"])


def _ensure_round_follows_hard_rules(repo: Any, event: Dict[str, Any], rnd: Dict[str, Any], settings: Settings) -> None:
    """Refuse to lock or publish a table that breaks a hard rule, e.g. one added after generating."""
    by_id, excluded, prior, allow_repeat = _hard_rule_context(repo, event, rnd, settings)
    for m in repo.get_round_matches(rnd["id"]):
        label = m.get("table_label") or f"Table {m.get('table_number')}"
        if any(pid not in by_id for pid in m["member_ids"]):
            err = "a guest at this table is no longer registered."
        else:
            err = validate_group_constraints(m["member_ids"], by_id, excluded, prior, allow_repeat)
        if err:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{label}: {err} Regenerate or fix the table with a manual swap first.",
            )


@router.post("/rounds/{round_id}/swap")
def manual_swap_or_assign(
    round_id: str,
    payload: ManualSwapRequest,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    lock = _get_round_lock(round_id)
    with lock:
        rnd = repo.get_round(round_id)
        if not rnd or rnd["event_id"] != event["id"]:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")
        if rnd["status"] in ("locked", "published"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot modify matches in a locked or published round.",
            )

        by_id, excluded, prior, allow_repeat = _hard_rule_context(repo, event, rnd, settings)
        matches = repo.get_round_matches(round_id)

        if payload.action == "swap":
            if not payload.participant_b_id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="participant_b_id is required for swap.")
            m_a = next((m for m in matches if payload.participant_a_id in m["member_ids"]), None)
            m_b = next((m for m in matches if payload.participant_b_id in m["member_ids"]), None)
            if not m_a or not m_b or m_a["id"] == m_b["id"]:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Select two participants from different matches.")

            new_a_members = [payload.participant_b_id if pid == payload.participant_a_id else pid for pid in m_a["member_ids"]]
            new_b_members = [payload.participant_a_id if pid == payload.participant_b_id else pid for pid in m_b["member_ids"]]

            for mems in (new_a_members, new_b_members):
                err = validate_group_constraints(mems, by_id, excluded, prior, allow_repeat)
                if err:
                    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=err)

            upd_a = {"match_id": m_a["id"], "member_ids": new_a_members, **score_group_members(new_a_members, by_id, rnd["weights"], rnd["round_type"])}
            upd_b = {"match_id": m_b["id"], "member_ids": new_b_members, **score_group_members(new_b_members, by_id, rnd["weights"], rnd["round_type"])}
            repo.update_match_members(round_id, [upd_a, upd_b])

        elif payload.action == "add_to_group":
            if not payload.target_match_id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="target_match_id is required.")
            if any(payload.participant_a_id in m["member_ids"] for m in matches):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Participant is already assigned in this round.")
            target = next((m for m in matches if m["id"] == payload.target_match_id), None)
            if not target:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target match not found.")
            if len(target["member_ids"]) >= 3 and rnd["round_type"] != "circle":
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Odd-attendance group cannot exceed 3 members.")

            new_members = target["member_ids"] + [payload.participant_a_id]
            err = validate_group_constraints(new_members, by_id, excluded, prior, allow_repeat)
            if err:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=err)

            upd = {"match_id": target["id"], "member_ids": new_members, **score_group_members(new_members, by_id, rnd["weights"], rnd["round_type"])}
            repo.update_match_members(round_id, [upd])

        elif payload.action == "create_pair":
            if not payload.participant_b_id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="participant_b_id is required.")
            if any(payload.participant_a_id in m["member_ids"] or payload.participant_b_id in m["member_ids"] for m in matches):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="One or both participants are already assigned.")
            new_members = [payload.participant_a_id, payload.participant_b_id]
            err = validate_group_constraints(new_members, by_id, excluded, prior, allow_repeat)
            if err:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=err)
            next_table = max([m.get("table_number") or 0 for m in matches], default=0) + 1
            scored = score_group_members(new_members, by_id, rnd["weights"], rnd["round_type"])
            repo.add_group_match(round_id, next_table, {"member_ids": new_members, **scored})

        record_audit(repo, event["id"], user.user_id, f"manual_{payload.action}", "event_round", round_id, payload.model_dump())
        return get_admin_round_matches(round_id, user=user, settings=settings)


@router.post("/rounds/{round_id}/lock")
def lock_round(
    round_id: str,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    with _get_round_lock(round_id):
        rnd = repo.get_round(round_id)
        if not rnd or rnd["event_id"] != event["id"]:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")
        if rnd["status"] == "published":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Round is already published.")
        if not repo.get_round_matches(round_id):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Generate matches before locking.")
        _ensure_round_follows_hard_rules(repo, event, rnd, settings)
        updated = repo.set_round_status(round_id, "locked")
        record_audit(repo, event["id"], user.user_id, "lock_round", "event_round", round_id, {})
        return updated


@router.post("/rounds/{round_id}/publish")
def publish_round(
    round_id: str,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    with _get_round_lock(round_id):
        rnd = repo.get_round(round_id)
        if not rnd or rnd["event_id"] != event["id"]:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")
        if not repo.get_round_matches(round_id):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Generate matches before publishing.")
        _ensure_round_follows_hard_rules(repo, event, rnd, settings)
        updated = repo.set_round_status(round_id, "published")
        record_audit(repo, event["id"], user.user_id, "publish_round", "event_round", round_id, {})
        return updated


@router.post("/rounds/{round_id}/unpublish")
def unpublish_round(
    round_id: str,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    with _get_round_lock(round_id):
        rnd = repo.get_round(round_id)
        if not rnd or rnd["event_id"] != event["id"]:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")
        updated = repo.set_round_status(round_id, "draft")
        record_audit(repo, event["id"], user.user_id, "unpublish_round", "event_round", round_id, {})
        return updated


@router.get("/exports/participants.csv")
def export_participants_csv_endpoint(
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    rows = list_admin_participants(user=user, settings=settings)
    csv_text = export_participants_csv(rows)
    record_audit(repo, event["id"], user.user_id, "export_participants_csv", "event", event["id"], {"count": len(rows)})
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="participants.csv"'},
    )


@router.get("/exports/round-{round_id}-tables.csv")
def export_round_tables_csv_endpoint(
    round_id: str,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    rnd = repo.get_round(round_id)
    if not rnd or rnd["event_id"] != event["id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Round not found.")
    matches = repo.get_round_matches(round_id)
    parts_by_id = {p["id"]: p for p in repo.list_participants(event["id"])}
    csv_text = export_round_tables_csv(rnd["name"], matches, parts_by_id)
    record_audit(repo, event["id"], user.user_id, "export_round_tables_csv", "event_round", round_id, {"rows": len(matches)})
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="round-{rnd["round_number"]}-tables.csv"'},
    )


@router.get("/feedback")
def get_admin_feedback(
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    items = repo.list_feedback(event["id"])
    n = len(items)
    if n == 0:
        return {
            "count": 0,
            "averages": {"comfort": 0, "conversation_quality": 0, "shared_interests_relevance": 0},
            "meaningful_connection_rate": 0,
            "would_attend_again_rate": 0,
            "favourite_rounds": [],
            "suggestions": [],
        }

    fav_counts: Counter[str] = Counter()
    rounds_by_id = {r["id"]: r["name"] for r in repo.list_rounds(event["id"])}
    for it in items:
        if it.get("favourite_round_id"):
            fav_counts[rounds_by_id.get(it["favourite_round_id"], "Other")] += 1

    return {
        "count": n,
        "averages": {
            "comfort": round(sum(i["comfort_rating"] for i in items) / n, 2),
            "conversation_quality": round(sum(i["conversation_quality_rating"] for i in items) / n, 2),
            "shared_interests_relevance": round(sum(i["shared_interests_relevance"] for i in items) / n, 2),
        },
        "meaningful_connection_rate": round(sum(1 for i in items if i["made_meaningful_connection"]) / n * 100, 1),
        "would_attend_again_rate": round(sum(1 for i in items if i["would_attend_again"]) / n * 100, 1),
        "favourite_rounds": [{"name": k, "count": v} for k, v in fav_counts.most_common()],
        "suggestions": [i["suggestions"] for i in items if i.get("suggestions")],
    }


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 100,
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    return repo.list_audit_logs(event["id"], limit=min(limit, 500))


@router.post("/privacy/purge-expired")
def trigger_retention_purge(
    user: AuthenticatedUser = Depends(require_organiser),
    settings: Settings = Depends(get_settings),
):
    repo = get_repo()
    event = repo.get_active_event(settings.default_event_slug)
    purged_count = purge_expired_personality_responses(repo)
    record_audit(
        repo,
        event["id"],
        user.user_id,
        "purge_expired_raw_responses",
        "personality_responses",
        None,
        {"purged_count": purged_count},
    )
    return {"purged_count": purged_count}

"""
CSV export service using Pandas with spreadsheet formula-injection protection.
Any cell beginning with =, +, -, @, tab, or carriage return (even after leading spaces)
is prefixed with a single quote (') before CSV serialization.
"""
from __future__ import annotations

import io
from typing import Any, Dict, List

import pandas as pd

DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (int, float, bool)):
        return value
    text = str(value)
    stripped = text.lstrip(" ")
    if stripped.startswith(DANGEROUS_PREFIXES):
        return "'" + text
    return text


def export_participants_csv(rows: List[Dict[str, Any]]) -> str:
    columns = [
        "participant_code",
        "full_name",
        "preferred_name",
        "email",
        "organisation",
        "preferred_languages",
        "status",
        "checked_in",
        "consent_personality_profiling",
        "consent_share_interests",
        "interests",
        "archetype",
    ]
    safe_rows = []
    for r in rows:
        safe_rows.append(
            {
                "participant_code": sanitize_csv_cell(r.get("participant_code", "")),
                "full_name": sanitize_csv_cell(r.get("full_name", "")),
                "preferred_name": sanitize_csv_cell(r.get("preferred_name", "")),
                "email": sanitize_csv_cell(r.get("email", "")),
                "organisation": sanitize_csv_cell(r.get("organisation") or ""),
                "preferred_languages": sanitize_csv_cell(", ".join(r.get("preferred_languages", []))),
                "status": sanitize_csv_cell(r.get("status", "")),
                "checked_in": r.get("checked_in", False),
                "consent_personality_profiling": r.get("consent_personality_profiling", False),
                "consent_share_interests": r.get("consent_share_interests", False),
                "interests": sanitize_csv_cell(", ".join(r.get("interests", []))),
                "archetype": sanitize_csv_cell(r.get("archetype") or ""),
            }
        )
    df = pd.DataFrame(safe_rows, columns=columns)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def export_round_tables_csv(round_name: str, matches: List[Dict[str, Any]], participants_by_id: Dict[str, Dict[str, Any]]) -> str:
    columns = [
        "round_name",
        "table_number",
        "table_label",
        "participant_codes",
        "preferred_names",
        "compatibility_score",
        "explanation",
        "status",
    ]
    safe_rows = []
    for m in matches:
        members = [participants_by_id.get(pid, {}) for pid in m.get("member_ids", [])]
        codes = ", ".join(mem.get("participant_code", pid) for mem, pid in zip(members, m.get("member_ids", [])))
        names = ", ".join(mem.get("preferred_name", "") for mem in members)
        safe_rows.append(
            {
                "round_name": sanitize_csv_cell(round_name),
                "table_number": m.get("table_number", ""),
                "table_label": sanitize_csv_cell(m.get("table_label", "")),
                "participant_codes": sanitize_csv_cell(codes),
                "preferred_names": sanitize_csv_cell(names),
                "compatibility_score": m.get("compatibility_score", ""),
                "explanation": sanitize_csv_cell(m.get("explanation_template", "")),
                "status": sanitize_csv_cell(m.get("status", "")),
            }
        )
    df = pd.DataFrame(safe_rows, columns=columns)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()

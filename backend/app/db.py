"""
Database repository layer supporting Supabase (PostgreSQL) in production
and SQLite for offline local development and automated testing.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

from supabase import Client, create_client

from app.config import Settings, get_settings

DEFAULT_INTERESTS = [
    ("music", "Music", "Music", 1),
    ("movies-tv", "Movies and TV shows", "Film", 2),
    ("travel", "Travel", "Plane", 3),
    ("sports-fitness", "Sports and fitness", "Dumbbell", 4),
    ("entrepreneurship", "Entrepreneurship", "Rocket", 5),
    ("technology-gaming", "Technology and gaming", "Gamepad2", 6),
    ("psychology-philosophy", "Psychology and philosophy", "Brain", 7),
    ("art-photography", "Art and photography", "Camera", 8),
    ("books-literature", "Books and literature", "BookOpen", 9),
    ("food-cafe-hopping", "Food and café hopping", "Coffee", 10),
    ("social-impact-volunteering", "Social impact and volunteering", "HeartHandshake", 11),
    ("fashion", "Fashion", "Sparkles", 12),
    ("science-innovation", "Science and innovation", "Atom", 13),
    ("personal-development", "Personal development", "Compass", 14),
    ("culture-languages", "Culture and languages", "Globe", 15),
    ("adventure-outdoor", "Adventure and outdoor activities", "Mountain", 16),
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _forget_companion_email(repo: Any, deleted: Dict[str, Any]) -> None:
    """After a guest deletes their data, drop their email from other guests' companion lists."""
    email = str(deleted.get("email") or "").strip().lower()
    if not email:
        return
    for p in repo.list_participants(deleted["event_id"]):
        emails = p.get("companion_emails") or []
        kept = [e for e in emails if str(e).strip().lower() != email]
        if len(kept) != len(emails):
            repo.update_participant(p["id"], {"companion_emails": kept})


class RepositoryProtocol(Protocol):
    def get_user_role(self, user_id: str) -> str: ...
    def set_user_role(self, user_id: str, role: str, assigned_by: Optional[str] = None) -> None: ...
    def get_active_event(self, slug: Optional[str] = None) -> Dict[str, Any]: ...
    def update_event(self, event_id: str, updates: Dict[str, Any]) -> Dict[str, Any]: ...
    def list_interests(self) -> List[Dict[str, Any]]: ...
    def get_participant_by_user(self, event_id: str, user_id: str) -> Optional[Dict[str, Any]]: ...
    def get_participant_by_id(self, participant_id: str) -> Optional[Dict[str, Any]]: ...
    def list_participants(self, event_id: str) -> List[Dict[str, Any]]: ...
    def create_participant(self, payload: Dict[str, Any], consents: Dict[str, Any]) -> Dict[str, Any]: ...
    def update_participant(self, participant_id: str, updates: Dict[str, Any]) -> Dict[str, Any]: ...
    def delete_participant_data(self, participant_id: str) -> None: ...
    def get_consents(self, participant_id: str) -> Optional[Dict[str, Any]]: ...
    def update_consents(self, participant_id: str, updates: Dict[str, Any]) -> Dict[str, Any]: ...
    def upsert_personality_responses(self, participant_id: str, answers: Dict[str, int], retention_days: int) -> Dict[str, Any]: ...
    def get_personality_responses(self, participant_id: str) -> Optional[Dict[str, Any]]: ...
    def upsert_personality_profile(self, participant_id: str, profile: Dict[str, Any]) -> Dict[str, Any]: ...
    def get_personality_profile(self, participant_id: str) -> Optional[Dict[str, Any]]: ...
    def upsert_preferences(self, participant_id: str, prefs: Dict[str, Any]) -> Dict[str, Any]: ...
    def get_preferences(self, participant_id: str) -> Optional[Dict[str, Any]]: ...
    def set_participant_interests(self, participant_id: str, interest_slugs: List[str]) -> List[Dict[str, Any]]: ...
    def get_participant_interests(self, participant_id: str) -> List[Dict[str, Any]]: ...
    def list_exclusions(self, event_id: str) -> List[Dict[str, Any]]: ...
    def create_exclusion(self, event_id: str, a_id: str, b_id: str, reason: Optional[str], source: str, created_by: Optional[str]) -> Dict[str, Any]: ...
    def deactivate_exclusion(self, exclusion_id: str) -> None: ...
    def list_rounds(self, event_id: str) -> List[Dict[str, Any]]: ...
    def get_round(self, round_id: str) -> Optional[Dict[str, Any]]: ...
    def create_round(self, event_id: str, payload: Dict[str, Any]) -> Dict[str, Any]: ...
    def update_round(self, round_id: str, updates: Dict[str, Any]) -> Dict[str, Any]: ...
    def replace_round_matches(self, round_id: str, tables: List[Dict[str, Any]], matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]: ...
    def get_round_matches(self, round_id: str) -> List[Dict[str, Any]]: ...
    def set_round_status(self, round_id: str, status: str) -> Dict[str, Any]: ...
    def update_match_members(self, round_id: str, match_updates: List[Dict[str, Any]]) -> None: ...
    def get_participant_matches(self, participant_id: str) -> List[Dict[str, Any]]: ...
    def create_assistance_request(self, payload: Dict[str, Any]) -> Dict[str, Any]: ...
    def list_assistance_requests(self, event_id: str) -> List[Dict[str, Any]]: ...
    def upsert_contact_consent(self, match_assignment_id: str, participant_id: str, consented: bool, shared_contact: Optional[str]) -> Dict[str, Any]: ...
    def get_contact_consents_for_match(self, match_assignment_id: str) -> List[Dict[str, Any]]: ...
    def upsert_feedback(self, event_id: str, participant_id: str, payload: Dict[str, Any]) -> Dict[str, Any]: ...
    def list_feedback(self, event_id: str) -> List[Dict[str, Any]]: ...
    def add_audit_log(self, event_id: Optional[str], actor_user_id: Optional[str], action: str, target_type: str, target_id: Optional[str], metadata: Dict[str, Any]) -> None: ...
    def list_audit_logs(self, event_id: str, limit: int = 100) -> List[Dict[str, Any]]: ...
    def purge_expired_raw_responses(self, now_iso: Optional[str] = None) -> int: ...


class SqliteRepository:
    """Thread-safe SQLite repository mirroring the PostgreSQL schema for local dev & pytest."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.RLock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS user_roles (
                    user_id TEXT PRIMARY KEY,
                    role TEXT NOT NULL DEFAULT 'participant' CHECK (role IN ('participant', 'organiser', 'admin')),
                    assigned_by TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY,
                    slug TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    subtitle TEXT NOT NULL,
                    headline TEXT NOT NULL,
                    supporting_text TEXT NOT NULL,
                    venue_name TEXT NOT NULL,
                    venue_address TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    capacity INTEGER NOT NULL DEFAULT 60,
                    round_duration_minutes INTEGER NOT NULL DEFAULT 20,
                    raw_response_retention_days INTEGER NOT NULL DEFAULT 30,
                    privacy_notice_version TEXT NOT NULL DEFAULT '1.0',
                    code_of_conduct_version TEXT NOT NULL DEFAULT '1.0',
                    is_active INTEGER NOT NULL DEFAULT 1,
                    branding_config TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS event_participant_counters (
                    event_id TEXT PRIMARY KEY REFERENCES events(id) ON DELETE CASCADE,
                    last_number INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS participants (
                    id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL,
                    participant_code TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    preferred_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    is_18_plus INTEGER NOT NULL CHECK (is_18_plus = 1),
                    organisation TEXT,
                    preferred_languages TEXT NOT NULL,
                    companion_emails TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'registered',
                    checked_in INTEGER NOT NULL DEFAULT 0,
                    checked_in_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(event_id, participant_code),
                    UNIQUE(event_id, user_id)
                );

                CREATE UNIQUE INDEX IF NOT EXISTS uq_part_email_lower
                    ON participants (event_id, lower(email));

                CREATE TABLE IF NOT EXISTS consent_records (
                    id TEXT PRIMARY KEY,
                    participant_id TEXT NOT NULL UNIQUE REFERENCES participants(id) ON DELETE CASCADE,
                    code_of_conduct_accepted INTEGER NOT NULL CHECK (code_of_conduct_accepted = 1),
                    code_of_conduct_accepted_at TEXT NOT NULL,
                    consent_personality_profiling INTEGER NOT NULL DEFAULT 0,
                    consent_share_interests INTEGER NOT NULL DEFAULT 0,
                    consent_contact_sharing INTEGER NOT NULL DEFAULT 0,
                    privacy_notice_version TEXT NOT NULL DEFAULT '1.0',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS personality_responses (
                    id TEXT PRIMARY KEY,
                    participant_id TEXT NOT NULL UNIQUE REFERENCES participants(id) ON DELETE CASCADE,
                    q1 INTEGER, q2 INTEGER, q3 INTEGER, q4 INTEGER,
                    q5 INTEGER, q6 INTEGER, q7 INTEGER, q8 INTEGER,
                    q9 INTEGER, q10 INTEGER, q11 INTEGER, q12 INTEGER,
                    submitted_at TEXT NOT NULL,
                    purge_after TEXT NOT NULL,
                    purged_at TEXT
                );

                CREATE TABLE IF NOT EXISTS personality_profiles (
                    id TEXT PRIMARY KEY,
                    participant_id TEXT NOT NULL UNIQUE REFERENCES participants(id) ON DELETE CASCADE,
                    profile_mode TEXT NOT NULL,
                    extraversion_raw REAL,
                    agreeableness_raw REAL,
                    intellect_raw REAL,
                    extraversion_norm REAL,
                    agreeableness_norm REAL,
                    intellect_norm REAL,
                    computed_archetype TEXT NOT NULL,
                    displayed_archetype TEXT,
                    archetype_hidden INTEGER NOT NULL DEFAULT 0,
                    calculated_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS participant_preferences (
                    id TEXT PRIMARY KEY,
                    participant_id TEXT NOT NULL UNIQUE REFERENCES participants(id) ON DELETE CASCADE,
                    conversation_depth TEXT NOT NULL,
                    initiation_style TEXT NOT NULL,
                    conversation_pace TEXT NOT NULL,
                    partner_preference TEXT NOT NULL,
                    event_goal TEXT NOT NULL,
                    different_energy_openness TEXT NOT NULL,
                    talk_for_hours_topic TEXT,
                    avoid_known_people TEXT NOT NULL,
                    private_organiser_note TEXT,
                    bucket_list TEXT,
                    unpopular_opinion TEXT,
                    surprising_fact TEXT,
                    three_words TEXT,
                    submitted_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS interests (
                    id TEXT PRIMARY KEY,
                    slug TEXT NOT NULL UNIQUE,
                    label TEXT NOT NULL UNIQUE,
                    icon_name TEXT NOT NULL,
                    sort_order INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS participant_interests (
                    participant_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                    interest_id TEXT NOT NULL REFERENCES interests(id) ON DELETE CASCADE,
                    PRIMARY KEY (participant_id, interest_id)
                );

                CREATE TABLE IF NOT EXISTS pairing_exclusions (
                    id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                    participant_a_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                    participant_b_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                    reason TEXT,
                    source TEXT NOT NULL DEFAULT 'organiser',
                    created_by TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    CHECK (participant_a_id < participant_b_id),
                    UNIQUE(event_id, participant_a_id, participant_b_id)
                );

                CREATE TABLE IF NOT EXISTS event_rounds (
                    id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                    round_number INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    round_type TEXT NOT NULL,
                    table_capacity INTEGER NOT NULL DEFAULT 2,
                    duration_minutes INTEGER NOT NULL DEFAULT 20,
                    allow_repeat_matches INTEGER NOT NULL DEFAULT 0,
                    weights TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'draft',
                    published_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(event_id, round_number)
                );

                CREATE TABLE IF NOT EXISTS table_assignments (
                    id TEXT PRIMARY KEY,
                    round_id TEXT NOT NULL REFERENCES event_rounds(id) ON DELETE CASCADE,
                    table_number INTEGER NOT NULL,
                    table_label TEXT NOT NULL,
                    capacity INTEGER NOT NULL DEFAULT 2,
                    is_locked INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(round_id, table_number)
                );

                CREATE TABLE IF NOT EXISTS match_assignments (
                    id TEXT PRIMARY KEY,
                    round_id TEXT NOT NULL REFERENCES event_rounds(id) ON DELETE CASCADE,
                    table_assignment_id TEXT REFERENCES table_assignments(id) ON DELETE SET NULL,
                    compatibility_score REAL,
                    score_breakdown TEXT NOT NULL DEFAULT '{}',
                    explanation_template TEXT NOT NULL DEFAULT '',
                    conversation_starters TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'draft',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS match_group_members (
                    id TEXT PRIMARY KEY,
                    round_id TEXT NOT NULL REFERENCES event_rounds(id) ON DELETE CASCADE,
                    match_assignment_id TEXT NOT NULL REFERENCES match_assignments(id) ON DELETE CASCADE,
                    participant_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                    UNIQUE(round_id, participant_id)
                );

                CREATE TABLE IF NOT EXISTS assistance_requests (
                    id TEXT PRIMARY KEY,
                    participant_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                    round_id TEXT REFERENCES event_rounds(id) ON DELETE SET NULL,
                    request_type TEXT NOT NULL,
                    message TEXT,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback (
                    id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                    participant_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                    comfort_rating INTEGER NOT NULL,
                    conversation_quality_rating INTEGER NOT NULL,
                    shared_interests_relevance INTEGER NOT NULL,
                    favourite_round_id TEXT,
                    made_meaningful_connection INTEGER NOT NULL,
                    would_attend_again INTEGER NOT NULL,
                    suggestions TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE(event_id, participant_id)
                );

                CREATE TABLE IF NOT EXISTS contact_share_consents (
                    id TEXT PRIMARY KEY,
                    match_assignment_id TEXT NOT NULL REFERENCES match_assignments(id) ON DELETE CASCADE,
                    participant_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
                    consented INTEGER NOT NULL DEFAULT 0,
                    shared_contact TEXT,
                    updated_at TEXT NOT NULL,
                    UNIQUE(match_assignment_id, participant_id)
                );

                CREATE TABLE IF NOT EXISTS admin_audit_logs (
                    id TEXT PRIMARY KEY,
                    event_id TEXT,
                    actor_user_id TEXT,
                    action TEXT NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id TEXT,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                """
            )
            # Older local databases were created before companion_emails existed
            cols = {r[1] for r in cur.execute("PRAGMA table_info(participants)").fetchall()}
            if "companion_emails" not in cols:
                cur.execute("ALTER TABLE participants ADD COLUMN companion_emails TEXT NOT NULL DEFAULT '[]'")
            self._upgrade_to_dinner_tables(cur)
            self._seed_defaults(cur)
            self._conn.commit()

    def _upgrade_to_dinner_tables(self, cur: sqlite3.Cursor) -> None:
        """Local databases made before the dinner-tables change get the same updates as
        supabase/migrations/004. Runs once: it looks for the old circle round's name."""
        ev = cur.execute("SELECT id FROM events WHERE slug = 'beyond-the-bio'").fetchone()
        if not ev or not cur.execute(
            "SELECT 1 FROM event_rounds WHERE event_id = ? AND round_type = 'circle' AND name = 'The Connection Circle'",
            (ev[0],),
        ).fetchone():
            return
        cur.execute(
            "UPDATE events SET capacity = 36, supporting_text = '36 people. 9 tables. Conversations beyond the ordinary.' WHERE id = ?",
            (ev[0],),
        )
        cur.execute(
            """
            DELETE FROM event_rounds
            WHERE event_id = ? AND round_type IN ('comfort', 'unexpected')
              AND NOT EXISTS (SELECT 1 FROM match_assignments ma WHERE ma.round_id = event_rounds.id)
            """,
            (ev[0],),
        )
        cur.execute(
            "UPDATE event_rounds SET name = 'Dinner Tables', table_capacity = 4 WHERE event_id = ? AND round_type = 'circle'",
            (ev[0],),
        )
        cur.execute(
            """
            UPDATE event_rounds SET round_number = 1
            WHERE event_id = ? AND round_type = 'circle'
              AND NOT EXISTS (
                  SELECT 1 FROM event_rounds o
                  WHERE o.event_id = event_rounds.event_id AND o.round_number = 1 AND o.id <> event_rounds.id
              )
            """,
            (ev[0],),
        )

    def _seed_defaults(self, cur: sqlite3.Cursor) -> None:
        ev = cur.execute("SELECT id FROM events WHERE slug = 'beyond-the-bio'").fetchone()
        if not ev:
            ev_id = str(uuid.uuid4())
            cur.execute(
                """
                INSERT INTO events (
                    id, slug, name, subtitle, headline, supporting_text,
                    venue_name, venue_address, event_date, capacity,
                    round_duration_minutes, raw_response_retention_days,
                    privacy_notice_version, code_of_conduct_version, is_active, branding_config
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev_id,
                    "beyond-the-bio",
                    "Beyond the Bio",
                    "An AIESEC Experience",
                    "Strangers today. Stories tomorrow.",
                    "36 people. 9 tables. Conversations beyond the ordinary.",
                    "Café Venue To Be Announced (Editable in Admin)",
                    "Address Configurable in Admin Dashboard",
                    "Date & Time To Be Announced",
                    36,
                    20,
                    30,
                    "1.0",
                    "1.0",
                    1,
                    json.dumps({"primary_cta": "Discover Your Personality", "secondary_cta": "How It Works", "host_organisation": "AIESEC"}),
                ),
            )
            now = utc_now_iso()
            rounds = [
                (1, "Dinner Tables", "circle", 4, {"interests": 35, "conversation": 30, "personality": 20, "goals": 15}),
            ]
            for num, name, rtype, cap, weights in rounds:
                cur.execute(
                    """
                    INSERT INTO event_rounds (id, event_id, round_number, name, round_type, table_capacity, duration_minutes, allow_repeat_matches, weights, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 20, 0, ?, 'draft', ?, ?)
                    """,
                    (str(uuid.uuid4()), ev_id, num, name, rtype, cap, json.dumps(weights), now, now),
                )

        for slug, label, icon, order in DEFAULT_INTERESTS:
            cur.execute(
                """
                INSERT OR IGNORE INTO interests (id, slug, label, icon_name, sort_order)
                VALUES (?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), slug, label, icon, order),
            )

    def _row_to_event(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["is_active"] = bool(d["is_active"])
        d["branding_config"] = json.loads(d["branding_config"] or "{}")
        return d

    def _row_to_participant(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["is_18_plus"] = bool(d["is_18_plus"])
        d["checked_in"] = bool(d["checked_in"])
        d["preferred_languages"] = json.loads(d["preferred_languages"])
        d["companion_emails"] = json.loads(d.get("companion_emails") or "[]")
        return d

    def _row_to_round(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["allow_repeat_matches"] = bool(d["allow_repeat_matches"])
        d["weights"] = json.loads(d["weights"])
        return d

    def get_user_role(self, user_id: str) -> str:
        with self._lock:
            row = self._conn.execute("SELECT role FROM user_roles WHERE user_id = ?", (user_id,)).fetchone()
            return row["role"] if row else "participant"

    def set_user_role(self, user_id: str, role: str, assigned_by: Optional[str] = None) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO user_roles (user_id, role, assigned_by, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET role = excluded.role, assigned_by = excluded.assigned_by
                """,
                (user_id, role, assigned_by, utc_now_iso()),
            )
            self._conn.commit()

    def get_active_event(self, slug: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if slug:
                row = self._conn.execute("SELECT * FROM events WHERE slug = ?", (slug,)).fetchone()
            else:
                row = self._conn.execute("SELECT * FROM events WHERE is_active = 1 LIMIT 1").fetchone()
            if not row:
                raise KeyError("Active event not found")
            return self._row_to_event(row)

    def update_event(self, event_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            allowed = {
                "name", "subtitle", "headline", "supporting_text",
                "venue_name", "venue_address", "event_date",
                "capacity", "round_duration_minutes", "raw_response_retention_days",
            }
            cols = []
            vals = []
            for k, v in updates.items():
                if k in allowed and v is not None:
                    cols.append(f"{k} = ?")
                    vals.append(v)
            if cols:
                vals.append(event_id)
                self._conn.execute(f"UPDATE events SET {', '.join(cols)} WHERE id = ?", vals)
                self._conn.commit()
            row = self._conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            return self._row_to_event(row)

    def list_interests(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM interests ORDER BY sort_order ASC").fetchall()
            return [dict(r) for r in rows]

    def get_participant_by_user(self, event_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM participants WHERE event_id = ? AND user_id = ?",
                (event_id, user_id),
            ).fetchone()
            return self._row_to_participant(row) if row else None

    def get_participant_by_id(self, participant_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM participants WHERE id = ?", (participant_id,)).fetchone()
            return self._row_to_participant(row) if row else None

    def list_participants(self, event_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM participants WHERE event_id = ? ORDER BY participant_code ASC",
                (event_id,),
            ).fetchall()
            return [self._row_to_participant(r) for r in rows]

    def create_participant(self, payload: Dict[str, Any], consents: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            event_id = payload["event_id"]
            now = utc_now_iso()
            # Generate AIE### atomically
            self._conn.execute(
                """
                INSERT INTO event_participant_counters (event_id, last_number) VALUES (?, 1)
                ON CONFLICT(event_id) DO UPDATE SET last_number = last_number + 1
                """,
                (event_id,),
            )
            num_row = self._conn.execute(
                "SELECT last_number FROM event_participant_counters WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            code = f"AIE{num_row['last_number']:03d}"
            pid = str(uuid.uuid4())
            self._conn.execute(
                """
                INSERT INTO participants (
                    id, event_id, user_id, participant_code, full_name, preferred_name,
                    email, is_18_plus, organisation, preferred_languages, companion_emails, status,
                    checked_in, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'registered', 0, ?, ?)
                """,
                (
                    pid,
                    event_id,
                    payload["user_id"],
                    code,
                    payload["full_name"],
                    payload["preferred_name"],
                    payload["email"],
                    1 if payload["is_18_plus"] else 0,
                    payload.get("organisation"),
                    json.dumps(payload["preferred_languages"]),
                    json.dumps(payload.get("companion_emails") or []),
                    now,
                    now,
                ),
            )
            self._conn.execute(
                """
                INSERT INTO consent_records (
                    id, participant_id, code_of_conduct_accepted, code_of_conduct_accepted_at,
                    consent_personality_profiling, consent_share_interests, consent_contact_sharing,
                    privacy_notice_version, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    pid,
                    1 if consents["code_of_conduct_accepted"] else 0,
                    now,
                    1 if consents.get("consent_personality_profiling", False) else 0,
                    1 if consents.get("consent_share_interests", False) else 0,
                    consents.get("privacy_notice_version", "1.0"),
                    now,
                ),
            )
            self._conn.commit()
            return self.get_participant_by_id(pid)  # type: ignore[return-value]

    def update_participant(self, participant_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            cols = ["updated_at = ?"]
            vals: List[Any] = [utc_now_iso()]
            for k in ("full_name", "preferred_name", "organisation", "status", "checked_in_at"):
                if k in updates:
                    cols.append(f"{k} = ?")
                    vals.append(updates[k])
            if "checked_in" in updates and updates["checked_in"] is not None:
                cols.append("checked_in = ?")
                vals.append(1 if updates["checked_in"] else 0)
            if "preferred_languages" in updates and updates["preferred_languages"] is not None:
                cols.append("preferred_languages = ?")
                vals.append(json.dumps(updates["preferred_languages"]))
            if "companion_emails" in updates and updates["companion_emails"] is not None:
                cols.append("companion_emails = ?")
                vals.append(json.dumps(updates["companion_emails"]))
            vals.append(participant_id)
            self._conn.execute(f"UPDATE participants SET {', '.join(cols)} WHERE id = ?", vals)
            self._conn.commit()
            return self.get_participant_by_id(participant_id)  # type: ignore[return-value]

    def delete_participant_data(self, participant_id: str) -> None:
        with self._lock:
            deleted = self.get_participant_by_id(participant_id)
            self._conn.execute("DELETE FROM participants WHERE id = ?", (participant_id,))
            self._conn.commit()
            if deleted:
                _forget_companion_email(self, deleted)

    def get_consents(self, participant_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM consent_records WHERE participant_id = ?", (participant_id,)
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            for b in ("code_of_conduct_accepted", "consent_personality_profiling", "consent_share_interests", "consent_contact_sharing"):
                d[b] = bool(d[b])
            return d

    def update_consents(self, participant_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            cols = ["updated_at = ?"]
            vals: List[Any] = [utc_now_iso()]
            for k in ("consent_personality_profiling", "consent_share_interests", "consent_contact_sharing"):
                if k in updates and updates[k] is not None:
                    cols.append(f"{k} = ?")
                    vals.append(1 if updates[k] else 0)
            vals.append(participant_id)
            self._conn.execute(f"UPDATE consent_records SET {', '.join(cols)} WHERE participant_id = ?", vals)
            self._conn.commit()
            return self.get_consents(participant_id)  # type: ignore[return-value]

    def upsert_personality_responses(self, participant_id: str, answers: Dict[str, int], retention_days: int) -> Dict[str, Any]:
        with self._lock:
            now_dt = datetime.now(timezone.utc)
            purge_dt = now_dt + timedelta(days=retention_days)
            rid = str(uuid.uuid4())
            self._conn.execute(
                """
                INSERT INTO personality_responses (
                    id, participant_id, q1, q2, q3, q4, q5, q6, q7, q8, q9, q10, q11, q12,
                    submitted_at, purge_after, purged_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                ON CONFLICT(participant_id) DO UPDATE SET
                    q1=excluded.q1, q2=excluded.q2, q3=excluded.q3, q4=excluded.q4,
                    q5=excluded.q5, q6=excluded.q6, q7=excluded.q7, q8=excluded.q8,
                    q9=excluded.q9, q10=excluded.q10, q11=excluded.q11, q12=excluded.q12,
                    submitted_at=excluded.submitted_at, purge_after=excluded.purge_after, purged_at=NULL
                """,
                (
                    rid, participant_id,
                    answers["q1"], answers["q2"], answers["q3"], answers["q4"],
                    answers["q5"], answers["q6"], answers["q7"], answers["q8"],
                    answers["q9"], answers["q10"], answers["q11"], answers["q12"],
                    now_dt.isoformat(), purge_dt.isoformat(),
                ),
            )
            self._conn.commit()
            return self.get_personality_responses(participant_id)  # type: ignore[return-value]

    def get_personality_responses(self, participant_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM personality_responses WHERE participant_id = ?", (participant_id,)
            ).fetchone()
            return dict(row) if row else None

    def upsert_personality_profile(self, participant_id: str, profile: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            now = utc_now_iso()
            self._conn.execute(
                """
                INSERT INTO personality_profiles (
                    id, participant_id, profile_mode,
                    extraversion_raw, agreeableness_raw, intellect_raw,
                    extraversion_norm, agreeableness_norm, intellect_norm,
                    computed_archetype, displayed_archetype, archetype_hidden,
                    calculated_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(participant_id) DO UPDATE SET
                    profile_mode=excluded.profile_mode,
                    extraversion_raw=excluded.extraversion_raw,
                    agreeableness_raw=excluded.agreeableness_raw,
                    intellect_raw=excluded.intellect_raw,
                    extraversion_norm=excluded.extraversion_norm,
                    agreeableness_norm=excluded.agreeableness_norm,
                    intellect_norm=excluded.intellect_norm,
                    computed_archetype=excluded.computed_archetype,
                    displayed_archetype=COALESCE(excluded.displayed_archetype, personality_profiles.displayed_archetype),
                    archetype_hidden=excluded.archetype_hidden,
                    updated_at=excluded.updated_at
                """,
                (
                    str(uuid.uuid4()),
                    participant_id,
                    profile["profile_mode"],
                    profile.get("extraversion_raw"),
                    profile.get("agreeableness_raw"),
                    profile.get("intellect_raw"),
                    profile.get("extraversion_norm"),
                    profile.get("agreeableness_norm"),
                    profile.get("intellect_norm"),
                    profile["computed_archetype"],
                    profile.get("displayed_archetype", profile["computed_archetype"]),
                    1 if profile.get("archetype_hidden", False) else 0,
                    now,
                    now,
                ),
            )
            self._conn.commit()
            return self.get_personality_profile(participant_id)  # type: ignore[return-value]

    def get_personality_profile(self, participant_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM personality_profiles WHERE participant_id = ?", (participant_id,)
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["archetype_hidden"] = bool(d["archetype_hidden"])
            return d

    def upsert_preferences(self, participant_id: str, prefs: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            now = utc_now_iso()
            self._conn.execute(
                """
                INSERT INTO participant_preferences (
                    id, participant_id, conversation_depth, initiation_style, conversation_pace,
                    partner_preference, event_goal, different_energy_openness, talk_for_hours_topic,
                    avoid_known_people, private_organiser_note, bucket_list, unpopular_opinion,
                    surprising_fact, three_words, submitted_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(participant_id) DO UPDATE SET
                    conversation_depth=excluded.conversation_depth,
                    initiation_style=excluded.initiation_style,
                    conversation_pace=excluded.conversation_pace,
                    partner_preference=excluded.partner_preference,
                    event_goal=excluded.event_goal,
                    different_energy_openness=excluded.different_energy_openness,
                    talk_for_hours_topic=excluded.talk_for_hours_topic,
                    avoid_known_people=excluded.avoid_known_people,
                    private_organiser_note=COALESCE(excluded.private_organiser_note, participant_preferences.private_organiser_note),
                    bucket_list=excluded.bucket_list,
                    unpopular_opinion=excluded.unpopular_opinion,
                    surprising_fact=excluded.surprising_fact,
                    three_words=excluded.three_words,
                    updated_at=excluded.updated_at
                """,
                (
                    str(uuid.uuid4()),
                    participant_id,
                    prefs["conversation_depth"],
                    prefs["initiation_style"],
                    prefs["conversation_pace"],
                    prefs["partner_preference"],
                    prefs["event_goal"],
                    prefs["different_energy_openness"],
                    prefs.get("talk_for_hours_topic"),
                    prefs["avoid_known_people"],
                    prefs.get("private_organiser_note"),
                    prefs.get("bucket_list"),
                    prefs.get("unpopular_opinion"),
                    prefs.get("surprising_fact"),
                    prefs.get("three_words"),
                    now,
                    now,
                ),
            )
            self._conn.commit()
            return self.get_preferences(participant_id)  # type: ignore[return-value]

    def get_preferences(self, participant_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM participant_preferences WHERE participant_id = ?", (participant_id,)
            ).fetchone()
            return dict(row) if row else None

    def set_participant_interests(self, participant_id: str, interest_slugs: List[str]) -> List[Dict[str, Any]]:
        with self._lock:
            self._conn.execute("DELETE FROM participant_interests WHERE participant_id = ?", (participant_id,))
            for slug in interest_slugs:
                row = self._conn.execute("SELECT id FROM interests WHERE slug = ?", (slug,)).fetchone()
                if not row:
                    raise ValueError(f"Invalid interest slug: {slug}")
                self._conn.execute(
                    "INSERT INTO participant_interests (participant_id, interest_id) VALUES (?, ?)",
                    (participant_id, row["id"]),
                )
            self._conn.commit()
            return self.get_participant_interests(participant_id)

    def get_participant_interests(self, participant_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT i.* FROM interests i
                JOIN participant_interests pi ON pi.interest_id = i.id
                WHERE pi.participant_id = ?
                ORDER BY i.sort_order ASC
                """,
                (participant_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_exclusions(self, event_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM pairing_exclusions WHERE event_id = ? AND is_active = 1 ORDER BY created_at DESC",
                (event_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["is_active"] = bool(d["is_active"])
                out.append(d)
            return out

    def create_exclusion(
        self, event_id: str, a_id: str, b_id: str, reason: Optional[str], source: str, created_by: Optional[str]
    ) -> Dict[str, Any]:
        pa, pb = sorted([a_id, b_id])
        if pa == pb:
            raise ValueError("Cannot exclude a participant from themselves.")
        with self._lock:
            eid = str(uuid.uuid4())
            now = utc_now_iso()
            self._conn.execute(
                """
                INSERT INTO pairing_exclusions (id, event_id, participant_a_id, participant_b_id, reason, source, created_by, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(event_id, participant_a_id, participant_b_id) DO UPDATE SET
                    is_active = 1, reason = COALESCE(excluded.reason, pairing_exclusions.reason)
                """,
                (eid, event_id, pa, pb, reason, source, created_by, now),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM pairing_exclusions WHERE event_id = ? AND participant_a_id = ? AND participant_b_id = ?",
                (event_id, pa, pb),
            ).fetchone()
            d = dict(row)
            d["is_active"] = bool(d["is_active"])
            return d

    def deactivate_exclusion(self, exclusion_id: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE pairing_exclusions SET is_active = 0 WHERE id = ?", (exclusion_id,))
            self._conn.commit()

    def list_rounds(self, event_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM event_rounds WHERE event_id = ? ORDER BY round_number ASC", (event_id,)
            ).fetchall()
            return [self._row_to_round(r) for r in rows]

    def get_round(self, round_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM event_rounds WHERE id = ?", (round_id,)).fetchone()
            return self._row_to_round(row) if row else None

    def create_round(self, event_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            max_num = self._conn.execute(
                "SELECT COALESCE(MAX(round_number), 0) AS m FROM event_rounds WHERE event_id = ?", (event_id,)
            ).fetchone()["m"]
            rid = str(uuid.uuid4())
            now = utc_now_iso()
            self._conn.execute(
                """
                INSERT INTO event_rounds (
                    id, event_id, round_number, name, round_type, table_capacity,
                    duration_minutes, allow_repeat_matches, weights, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)
                """,
                (
                    rid,
                    event_id,
                    max_num + 1,
                    payload["name"],
                    payload["round_type"],
                    payload["table_capacity"],
                    payload["duration_minutes"],
                    1 if payload.get("allow_repeat_matches", False) else 0,
                    json.dumps(payload["weights"]),
                    now,
                    now,
                ),
            )
            self._conn.commit()
            return self.get_round(rid)  # type: ignore[return-value]

    def update_round(self, round_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            cols = ["updated_at = ?"]
            vals: List[Any] = [utc_now_iso()]
            for k in ("name", "table_capacity", "duration_minutes"):
                if k in updates and updates[k] is not None:
                    cols.append(f"{k} = ?")
                    vals.append(updates[k])
            if "allow_repeat_matches" in updates and updates["allow_repeat_matches"] is not None:
                cols.append("allow_repeat_matches = ?")
                vals.append(1 if updates["allow_repeat_matches"] else 0)
            if "weights" in updates and updates["weights"] is not None:
                cols.append("weights = ?")
                vals.append(json.dumps(updates["weights"]))
            vals.append(round_id)
            self._conn.execute(f"UPDATE event_rounds SET {', '.join(cols)} WHERE id = ?", vals)
            self._conn.commit()
            return self.get_round(round_id)  # type: ignore[return-value]

    def replace_round_matches(
        self, round_id: str, tables: List[Dict[str, Any]], matches: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        with self._lock:
            self._conn.execute("DELETE FROM match_group_members WHERE round_id = ?", (round_id,))
            self._conn.execute("DELETE FROM match_assignments WHERE round_id = ?", (round_id,))
            self._conn.execute("DELETE FROM table_assignments WHERE round_id = ?", (round_id,))
            now = utc_now_iso()
            table_id_by_num: Dict[int, str] = {}
            for t in tables:
                tid = str(uuid.uuid4())
                table_id_by_num[t["table_number"]] = tid
                self._conn.execute(
                    """
                    INSERT INTO table_assignments (id, round_id, table_number, table_label, capacity, is_locked)
                    VALUES (?, ?, ?, ?, ?, 0)
                    """,
                    (tid, round_id, t["table_number"], t["table_label"], t["capacity"]),
                )
            for m in matches:
                mid = str(uuid.uuid4())
                tid = table_id_by_num.get(m["table_number"])
                self._conn.execute(
                    """
                    INSERT INTO match_assignments (
                        id, round_id, table_assignment_id, compatibility_score,
                        score_breakdown, explanation_template, conversation_starters,
                        status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)
                    """,
                    (
                        mid,
                        round_id,
                        tid,
                        m["compatibility_score"],
                        json.dumps(m["score_breakdown"]),
                        m["explanation_template"],
                        json.dumps(m["conversation_starters"]),
                        now,
                        now,
                    ),
                )
                for pid in m["member_ids"]:
                    self._conn.execute(
                        """
                        INSERT INTO match_group_members (id, round_id, match_assignment_id, participant_id)
                        VALUES (?, ?, ?, ?)
                        """,
                        (str(uuid.uuid4()), round_id, mid, pid),
                    )
            self._conn.commit()
            return self.get_round_matches(round_id)

    def get_round_matches(self, round_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT ma.*, ta.table_number, ta.table_label, ta.capacity AS table_capacity
                FROM match_assignments ma
                LEFT JOIN table_assignments ta ON ta.id = ma.table_assignment_id
                WHERE ma.round_id = ?
                ORDER BY ta.table_number ASC, ma.created_at ASC
                """,
                (round_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["score_breakdown"] = json.loads(d["score_breakdown"] or "{}")
                d["conversation_starters"] = json.loads(d["conversation_starters"] or "[]")
                members = self._conn.execute(
                    "SELECT participant_id FROM match_group_members WHERE match_assignment_id = ?",
                    (d["id"],),
                ).fetchall()
                d["member_ids"] = [m["participant_id"] for m in members]
                out.append(d)
            return out

    def set_round_status(self, round_id: str, status: str) -> Dict[str, Any]:
        with self._lock:
            now = utc_now_iso()
            pub_at = now if status == "published" else None
            self._conn.execute(
                "UPDATE event_rounds SET status = ?, published_at = COALESCE(?, published_at), updated_at = ? WHERE id = ?",
                (status, pub_at, now, round_id),
            )
            self._conn.execute(
                "UPDATE match_assignments SET status = ?, updated_at = ? WHERE round_id = ?",
                (status, now, round_id),
            )
            self._conn.execute(
                "UPDATE table_assignments SET is_locked = ? WHERE round_id = ?",
                (1 if status in ("locked", "published") else 0, round_id),
            )
            self._conn.commit()
            return self.get_round(round_id)  # type: ignore[return-value]

    def update_match_members(self, round_id: str, match_updates: List[Dict[str, Any]]) -> None:
        with self._lock:
            now = utc_now_iso()
            # Clear members of touched matches first so unique(round_id, participant_id) never conflicts mid-swap
            for upd in match_updates:
                self._conn.execute(
                    "DELETE FROM match_group_members WHERE match_assignment_id = ?", (upd["match_id"],)
                )
            for upd in match_updates:
                mid = upd["match_id"]
                self._conn.execute(
                    """
                    UPDATE match_assignments
                    SET compatibility_score = ?, score_breakdown = ?, explanation_template = ?,
                        conversation_starters = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        upd["compatibility_score"],
                        json.dumps(upd["score_breakdown"]),
                        upd["explanation_template"],
                        json.dumps(upd["conversation_starters"]),
                        now,
                        mid,
                    ),
                )
                for pid in upd["member_ids"]:
                    self._conn.execute(
                        "INSERT INTO match_group_members (id, round_id, match_assignment_id, participant_id) VALUES (?, ?, ?, ?)",
                        (str(uuid.uuid4()), round_id, mid, pid),
                    )
            self._conn.commit()

    def add_group_match(self, round_id: str, table_number: int, match_data: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            now = utc_now_iso()
            tid = str(uuid.uuid4())
            self._conn.execute(
                "INSERT INTO table_assignments (id, round_id, table_number, table_label, capacity, is_locked) VALUES (?, ?, ?, ?, ?, 0)",
                (tid, round_id, table_number, f"Table {table_number}", len(match_data["member_ids"])),
            )
            mid = str(uuid.uuid4())
            self._conn.execute(
                """
                INSERT INTO match_assignments (
                    id, round_id, table_assignment_id, compatibility_score,
                    score_breakdown, explanation_template, conversation_starters,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)
                """,
                (
                    mid, round_id, tid,
                    match_data["compatibility_score"],
                    json.dumps(match_data["score_breakdown"]),
                    match_data["explanation_template"],
                    json.dumps(match_data["conversation_starters"]),
                    now, now,
                ),
            )
            for pid in match_data["member_ids"]:
                self._conn.execute(
                    "INSERT INTO match_group_members (id, round_id, match_assignment_id, participant_id) VALUES (?, ?, ?, ?)",
                    (str(uuid.uuid4()), round_id, mid, pid),
                )
            self._conn.commit()
            return next(m for m in self.get_round_matches(round_id) if m["id"] == mid)

    def get_participant_matches(self, participant_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT ma.id, ma.round_id, ma.explanation_template, ma.conversation_starters, ma.status,
                       er.round_number, er.name AS round_name, er.round_type, er.duration_minutes,
                       ta.table_number, ta.table_label
                FROM match_group_members mgm
                JOIN match_assignments ma ON ma.id = mgm.match_assignment_id
                JOIN event_rounds er ON er.id = ma.round_id
                LEFT JOIN table_assignments ta ON ta.id = ma.table_assignment_id
                WHERE mgm.participant_id = ? AND er.status = 'published' AND ma.status = 'published'
                ORDER BY er.round_number ASC
                """,
                (participant_id,),
            ).fetchall()
            results = []
            for r in rows:
                d = dict(r)
                d["conversation_starters"] = json.loads(d["conversation_starters"] or "[]")
                peers = self._conn.execute(
                    "SELECT participant_id FROM match_group_members WHERE match_assignment_id = ? AND participant_id <> ?",
                    (d["id"], participant_id),
                ).fetchall()
                d["peer_ids"] = [p["participant_id"] for p in peers]
                results.append(d)
            return results

    def create_assistance_request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            aid = str(uuid.uuid4())
            now = utc_now_iso()
            self._conn.execute(
                """
                INSERT INTO assistance_requests (id, participant_id, round_id, request_type, message, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'open', ?)
                """,
                (aid, payload["participant_id"], payload.get("round_id"), payload["request_type"], payload.get("message"), now),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM assistance_requests WHERE id = ?", (aid,)).fetchone()
            return dict(row)

    def list_assistance_requests(self, event_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT ar.*, p.participant_code, p.preferred_name
                FROM assistance_requests ar
                JOIN participants p ON p.id = ar.participant_id
                WHERE p.event_id = ?
                ORDER BY ar.created_at DESC
                """,
                (event_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_contact_consent(
        self, match_assignment_id: str, participant_id: str, consented: bool, shared_contact: Optional[str]
    ) -> Dict[str, Any]:
        with self._lock:
            now = utc_now_iso()
            self._conn.execute(
                """
                INSERT INTO contact_share_consents (id, match_assignment_id, participant_id, consented, shared_contact, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(match_assignment_id, participant_id) DO UPDATE SET
                    consented=excluded.consented,
                    shared_contact=COALESCE(excluded.shared_contact, contact_share_consents.shared_contact),
                    updated_at=excluded.updated_at
                """,
                (str(uuid.uuid4()), match_assignment_id, participant_id, 1 if consented else 0, shared_contact, now),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM contact_share_consents WHERE match_assignment_id = ? AND participant_id = ?",
                (match_assignment_id, participant_id),
            ).fetchone()
            d = dict(row)
            d["consented"] = bool(d["consented"])
            return d

    def get_contact_consents_for_match(self, match_assignment_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM contact_share_consents WHERE match_assignment_id = ?", (match_assignment_id,)
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["consented"] = bool(d["consented"])
                out.append(d)
            return out

    def upsert_feedback(self, event_id: str, participant_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            now = utc_now_iso()
            self._conn.execute(
                """
                INSERT INTO feedback (
                    id, event_id, participant_id, comfort_rating, conversation_quality_rating,
                    shared_interests_relevance, favourite_round_id, made_meaningful_connection,
                    would_attend_again, suggestions, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id, participant_id) DO UPDATE SET
                    comfort_rating=excluded.comfort_rating,
                    conversation_quality_rating=excluded.conversation_quality_rating,
                    shared_interests_relevance=excluded.shared_interests_relevance,
                    favourite_round_id=excluded.favourite_round_id,
                    made_meaningful_connection=excluded.made_meaningful_connection,
                    would_attend_again=excluded.would_attend_again,
                    suggestions=excluded.suggestions
                """,
                (
                    str(uuid.uuid4()),
                    event_id,
                    participant_id,
                    payload["comfort_rating"],
                    payload["conversation_quality_rating"],
                    payload["shared_interests_relevance"],
                    payload.get("favourite_round_id"),
                    1 if payload["made_meaningful_connection"] else 0,
                    1 if payload["would_attend_again"] else 0,
                    payload.get("suggestions"),
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM feedback WHERE event_id = ? AND participant_id = ?", (event_id, participant_id)
            ).fetchone()
            d = dict(row)
            d["made_meaningful_connection"] = bool(d["made_meaningful_connection"])
            d["would_attend_again"] = bool(d["would_attend_again"])
            return d

    def list_feedback(self, event_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM feedback WHERE event_id = ? ORDER BY created_at DESC", (event_id,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["made_meaningful_connection"] = bool(d["made_meaningful_connection"])
                d["would_attend_again"] = bool(d["would_attend_again"])
                out.append(d)
            return out

    def add_audit_log(
        self,
        event_id: Optional[str],
        actor_user_id: Optional[str],
        action: str,
        target_type: str,
        target_id: Optional[str],
        metadata: Dict[str, Any],
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO admin_audit_logs (id, event_id, actor_user_id, action, target_type, target_id, metadata, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), event_id, actor_user_id, action, target_type, target_id, json.dumps(metadata), utc_now_iso()),
            )
            self._conn.commit()

    def list_audit_logs(self, event_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM admin_audit_logs WHERE event_id = ? ORDER BY created_at DESC LIMIT ?",
                (event_id, limit),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["metadata"] = json.loads(d["metadata"] or "{}")
                out.append(d)
            return out

    def purge_expired_raw_responses(self, now_iso: Optional[str] = None) -> int:
        cutoff = now_iso or utc_now_iso()
        with self._lock:
            cur = self._conn.execute(
                """
                UPDATE personality_responses
                SET q1=NULL, q2=NULL, q3=NULL, q4=NULL, q5=NULL, q6=NULL,
                    q7=NULL, q8=NULL, q9=NULL, q10=NULL, q11=NULL, q12=NULL,
                    purged_at=?
                WHERE purged_at IS NULL AND purge_after <= ?
                """,
                (cutoff, cutoff),
            )
            self._conn.commit()
            return cur.rowcount


class SupabaseRepository:
    """Production Supabase PostgreSQL repository using the service-role client."""

    def __init__(self, url: str, service_key: str) -> None:
        if not url or not service_key:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for supabase backend.")
        self.client: Client = create_client(url, service_key)

    def get_user_role(self, user_id: str) -> str:
        res = self.client.table("user_roles").select("role").eq("user_id", user_id).limit(1).execute()
        return res.data[0]["role"] if res.data else "participant"

    def set_user_role(self, user_id: str, role: str, assigned_by: Optional[str] = None) -> None:
        self.client.table("user_roles").upsert(
            {"user_id": user_id, "role": role, "assigned_by": assigned_by},
            on_conflict="user_id",
        ).execute()

    def get_active_event(self, slug: Optional[str] = None) -> Dict[str, Any]:
        q = self.client.table("events").select("*")
        if slug:
            q = q.eq("slug", slug)
        else:
            q = q.eq("is_active", True)
        res = q.limit(1).execute()
        if not res.data:
            raise KeyError("Active event not found")
        return res.data[0]

    def update_event(self, event_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        clean = {k: v for k, v in updates.items() if v is not None}
        if clean:
            clean["updated_at"] = utc_now_iso()
            self.client.table("events").update(clean).eq("id", event_id).execute()
        res = self.client.table("events").select("*").eq("id", event_id).single().execute()
        return res.data

    def list_interests(self) -> List[Dict[str, Any]]:
        res = self.client.table("interests").select("*").order("sort_order").execute()
        return res.data

    def get_participant_by_user(self, event_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        res = (
            self.client.table("participants")
            .select("*")
            .eq("event_id", event_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None

    def get_participant_by_id(self, participant_id: str) -> Optional[Dict[str, Any]]:
        res = self.client.table("participants").select("*").eq("id", participant_id).limit(1).execute()
        return res.data[0] if res.data else None

    def list_participants(self, event_id: str) -> List[Dict[str, Any]]:
        res = (
            self.client.table("participants")
            .select("*")
            .eq("event_id", event_id)
            .order("participant_code")
            .execute()
        )
        return res.data

    def create_participant(self, payload: Dict[str, Any], consents: Dict[str, Any]) -> Dict[str, Any]:
        row = {
            "event_id": payload["event_id"],
            "user_id": payload["user_id"],
            "participant_code": "",
            "full_name": payload["full_name"],
            "preferred_name": payload["preferred_name"],
            "email": payload["email"],
            "is_18_plus": payload["is_18_plus"],
            "organisation": payload.get("organisation"),
            "preferred_languages": payload["preferred_languages"],
            "companion_emails": payload.get("companion_emails") or [],
            "status": "registered",
            "checked_in": False,
        }
        res = self.client.table("participants").insert(row).execute()
        created = res.data[0]
        self.client.table("consent_records").insert(
            {
                "participant_id": created["id"],
                "code_of_conduct_accepted": consents["code_of_conduct_accepted"],
                "consent_personality_profiling": consents.get("consent_personality_profiling", False),
                "consent_share_interests": consents.get("consent_share_interests", False),
                "consent_contact_sharing": False,
                "privacy_notice_version": consents.get("privacy_notice_version", "1.0"),
            }
        ).execute()
        return created

    def update_participant(self, participant_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        clean = {k: v for k, v in updates.items() if v is not None}
        clean["updated_at"] = utc_now_iso()
        self.client.table("participants").update(clean).eq("id", participant_id).execute()
        return self.get_participant_by_id(participant_id)  # type: ignore[return-value]

    def delete_participant_data(self, participant_id: str) -> None:
        deleted = self.get_participant_by_id(participant_id)
        self.client.table("participants").delete().eq("id", participant_id).execute()
        if deleted:
            _forget_companion_email(self, deleted)

    def get_consents(self, participant_id: str) -> Optional[Dict[str, Any]]:
        res = self.client.table("consent_records").select("*").eq("participant_id", participant_id).limit(1).execute()
        return res.data[0] if res.data else None

    def update_consents(self, participant_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        clean = {k: v for k, v in updates.items() if v is not None}
        clean["updated_at"] = utc_now_iso()
        self.client.table("consent_records").update(clean).eq("participant_id", participant_id).execute()
        return self.get_consents(participant_id)  # type: ignore[return-value]

    def upsert_personality_responses(self, participant_id: str, answers: Dict[str, int], retention_days: int) -> Dict[str, Any]:
        now_dt = datetime.now(timezone.utc)
        purge_dt = now_dt + timedelta(days=retention_days)
        row = {
            "participant_id": participant_id,
            **answers,
            "submitted_at": now_dt.isoformat(),
            "purge_after": purge_dt.isoformat(),
            "purged_at": None,
        }
        res = self.client.table("personality_responses").upsert(row, on_conflict="participant_id").execute()
        return res.data[0]

    def get_personality_responses(self, participant_id: str) -> Optional[Dict[str, Any]]:
        res = self.client.table("personality_responses").select("*").eq("participant_id", participant_id).limit(1).execute()
        return res.data[0] if res.data else None

    def upsert_personality_profile(self, participant_id: str, profile: Dict[str, Any]) -> Dict[str, Any]:
        row = {"participant_id": participant_id, **profile, "updated_at": utc_now_iso()}
        res = self.client.table("personality_profiles").upsert(row, on_conflict="participant_id").execute()
        return res.data[0]

    def get_personality_profile(self, participant_id: str) -> Optional[Dict[str, Any]]:
        res = self.client.table("personality_profiles").select("*").eq("participant_id", participant_id).limit(1).execute()
        return res.data[0] if res.data else None

    def upsert_preferences(self, participant_id: str, prefs: Dict[str, Any]) -> Dict[str, Any]:
        row = {"participant_id": participant_id, **prefs, "updated_at": utc_now_iso()}
        res = self.client.table("participant_preferences").upsert(row, on_conflict="participant_id").execute()
        return res.data[0]

    def get_preferences(self, participant_id: str) -> Optional[Dict[str, Any]]:
        res = self.client.table("participant_preferences").select("*").eq("participant_id", participant_id).limit(1).execute()
        return res.data[0] if res.data else None

    def set_participant_interests(self, participant_id: str, interest_slugs: List[str]) -> List[Dict[str, Any]]:
        all_int = {item["slug"]: item["id"] for item in self.list_interests()}
        self.client.table("participant_interests").delete().eq("participant_id", participant_id).execute()
        rows = []
        for slug in interest_slugs:
            if slug not in all_int:
                raise ValueError(f"Invalid interest slug: {slug}")
            rows.append({"participant_id": participant_id, "interest_id": all_int[slug]})
        self.client.table("participant_interests").insert(rows).execute()
        return self.get_participant_interests(participant_id)

    def get_participant_interests(self, participant_id: str) -> List[Dict[str, Any]]:
        res = (
            self.client.table("participant_interests")
            .select("interests(*)")
            .eq("participant_id", participant_id)
            .execute()
        )
        items = [r["interests"] for r in res.data if r.get("interests")]
        items.sort(key=lambda x: x["sort_order"])
        return items

    def list_exclusions(self, event_id: str) -> List[Dict[str, Any]]:
        res = (
            self.client.table("pairing_exclusions")
            .select("*")
            .eq("event_id", event_id)
            .eq("is_active", True)
            .order("created_at", desc=True)
            .execute()
        )
        return res.data

    def create_exclusion(
        self, event_id: str, a_id: str, b_id: str, reason: Optional[str], source: str, created_by: Optional[str]
    ) -> Dict[str, Any]:
        pa, pb = sorted([a_id, b_id])
        if pa == pb:
            raise ValueError("Cannot exclude a participant from themselves.")
        res = (
            self.client.table("pairing_exclusions")
            .upsert(
                {
                    "event_id": event_id,
                    "participant_a_id": pa,
                    "participant_b_id": pb,
                    "reason": reason,
                    "source": source,
                    "created_by": created_by,
                    "is_active": True,
                },
                on_conflict="event_id,participant_a_id,participant_b_id",
            )
            .execute()
        )
        return res.data[0]

    def deactivate_exclusion(self, exclusion_id: str) -> None:
        self.client.table("pairing_exclusions").update({"is_active": False}).eq("id", exclusion_id).execute()

    def list_rounds(self, event_id: str) -> List[Dict[str, Any]]:
        res = self.client.table("event_rounds").select("*").eq("event_id", event_id).order("round_number").execute()
        return res.data

    def get_round(self, round_id: str) -> Optional[Dict[str, Any]]:
        res = self.client.table("event_rounds").select("*").eq("id", round_id).limit(1).execute()
        return res.data[0] if res.data else None

    def create_round(self, event_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.list_rounds(event_id)
        next_num = max([r["round_number"] for r in existing], default=0) + 1
        res = self.client.table("event_rounds").insert(
            {"event_id": event_id, "round_number": next_num, **payload, "status": "draft"}
        ).execute()
        return res.data[0]

    def update_round(self, round_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        clean = {k: v for k, v in updates.items() if v is not None}
        clean["updated_at"] = utc_now_iso()
        self.client.table("event_rounds").update(clean).eq("id", round_id).execute()
        return self.get_round(round_id)  # type: ignore[return-value]

    def replace_round_matches(
        self, round_id: str, tables: List[Dict[str, Any]], matches: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        self.client.table("match_group_members").delete().eq("round_id", round_id).execute()
        self.client.table("match_assignments").delete().eq("round_id", round_id).execute()
        self.client.table("table_assignments").delete().eq("round_id", round_id).execute()

        table_id_by_num: Dict[int, str] = {}
        if tables:
            t_res = self.client.table("table_assignments").insert(
                [{"round_id": round_id, **t, "is_locked": False} for t in tables]
            ).execute()
            for t in t_res.data:
                table_id_by_num[t["table_number"]] = t["id"]

        for m in matches:
            m_res = self.client.table("match_assignments").insert(
                {
                    "round_id": round_id,
                    "table_assignment_id": table_id_by_num.get(m["table_number"]),
                    "compatibility_score": m["compatibility_score"],
                    "score_breakdown": m["score_breakdown"],
                    "explanation_template": m["explanation_template"],
                    "conversation_starters": m["conversation_starters"],
                    "status": "draft",
                }
            ).execute()
            mid = m_res.data[0]["id"]
            self.client.table("match_group_members").insert(
                [{"round_id": round_id, "match_assignment_id": mid, "participant_id": pid} for pid in m["member_ids"]]
            ).execute()
        return self.get_round_matches(round_id)

    def get_round_matches(self, round_id: str) -> List[Dict[str, Any]]:
        res = (
            self.client.table("match_assignments")
            .select("*, table_assignments(table_number, table_label, capacity), match_group_members(participant_id)")
            .eq("round_id", round_id)
            .execute()
        )
        out = []
        for row in res.data:
            ta = row.pop("table_assignments", None) or {}
            members = row.pop("match_group_members", []) or []
            row["table_number"] = ta.get("table_number")
            row["table_label"] = ta.get("table_label")
            row["table_capacity"] = ta.get("capacity")
            row["member_ids"] = [m["participant_id"] for m in members]
            out.append(row)
        out.sort(key=lambda x: (x.get("table_number") or 9999, x.get("created_at", "")))
        return out

    def set_round_status(self, round_id: str, status: str) -> Dict[str, Any]:
        now = utc_now_iso()
        upd = {"status": status, "updated_at": now}
        if status == "published":
            upd["published_at"] = now
        self.client.table("event_rounds").update(upd).eq("id", round_id).execute()
        self.client.table("match_assignments").update({"status": status, "updated_at": now}).eq("round_id", round_id).execute()
        self.client.table("table_assignments").update({"is_locked": status in ("locked", "published")}).eq("round_id", round_id).execute()
        return self.get_round(round_id)  # type: ignore[return-value]

    def update_match_members(self, round_id: str, match_updates: List[Dict[str, Any]]) -> None:
        now = utc_now_iso()
        for upd in match_updates:
            self.client.table("match_group_members").delete().eq("match_assignment_id", upd["match_id"]).execute()
        for upd in match_updates:
            mid = upd["match_id"]
            self.client.table("match_assignments").update(
                {
                    "compatibility_score": upd["compatibility_score"],
                    "score_breakdown": upd["score_breakdown"],
                    "explanation_template": upd["explanation_template"],
                    "conversation_starters": upd["conversation_starters"],
                    "updated_at": now,
                }
            ).eq("id", mid).execute()
            self.client.table("match_group_members").insert(
                [{"round_id": round_id, "match_assignment_id": mid, "participant_id": pid} for pid in upd["member_ids"]]
            ).execute()

    def add_group_match(self, round_id: str, table_number: int, match_data: Dict[str, Any]) -> Dict[str, Any]:
        t_res = self.client.table("table_assignments").insert(
            {
                "round_id": round_id,
                "table_number": table_number,
                "table_label": f"Table {table_number}",
                "capacity": len(match_data["member_ids"]),
                "is_locked": False,
            }
        ).execute()
        tid = t_res.data[0]["id"]
        m_res = self.client.table("match_assignments").insert(
            {
                "round_id": round_id,
                "table_assignment_id": tid,
                "compatibility_score": match_data["compatibility_score"],
                "score_breakdown": match_data["score_breakdown"],
                "explanation_template": match_data["explanation_template"],
                "conversation_starters": match_data["conversation_starters"],
                "status": "draft",
            }
        ).execute()
        mid = m_res.data[0]["id"]
        self.client.table("match_group_members").insert(
            [{"round_id": round_id, "match_assignment_id": mid, "participant_id": pid} for pid in match_data["member_ids"]]
        ).execute()
        return next(m for m in self.get_round_matches(round_id) if m["id"] == mid)

    def get_participant_matches(self, participant_id: str) -> List[Dict[str, Any]]:
        mem_res = (
            self.client.table("match_group_members")
            .select("match_assignment_id")
            .eq("participant_id", participant_id)
            .execute()
        )
        mids = [m["match_assignment_id"] for m in mem_res.data]
        if not mids:
            return []
        res = (
            self.client.table("match_assignments")
            .select("id, round_id, explanation_template, conversation_starters, status, event_rounds!inner(round_number, name, round_type, duration_minutes, status), table_assignments(table_number, table_label), match_group_members(participant_id)")
            .in_("id", mids)
            .eq("status", "published")
            .eq("event_rounds.status", "published")
            .execute()
        )
        results = []
        for row in res.data:
            er = row.get("event_rounds") or {}
            ta = row.get("table_assignments") or {}
            members = row.get("match_group_members") or []
            results.append(
                {
                    "id": row["id"],
                    "round_id": row["round_id"],
                    "explanation_template": row["explanation_template"],
                    "conversation_starters": row["conversation_starters"] or [],
                    "status": row["status"],
                    "round_number": er.get("round_number"),
                    "round_name": er.get("name"),
                    "round_type": er.get("round_type"),
                    "duration_minutes": er.get("duration_minutes"),
                    "table_number": ta.get("table_number"),
                    "table_label": ta.get("table_label"),
                    "peer_ids": [m["participant_id"] for m in members if m["participant_id"] != participant_id],
                }
            )
        results.sort(key=lambda x: x.get("round_number") or 0)
        return results

    def create_assistance_request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        res = self.client.table("assistance_requests").insert(payload).execute()
        return res.data[0]

    def list_assistance_requests(self, event_id: str) -> List[Dict[str, Any]]:
        res = (
            self.client.table("assistance_requests")
            .select("*, participants!inner(event_id, participant_code, preferred_name)")
            .eq("participants.event_id", event_id)
            .order("created_at", desc=True)
            .execute()
        )
        out = []
        for row in res.data:
            p = row.pop("participants", {}) or {}
            row["participant_code"] = p.get("participant_code")
            row["preferred_name"] = p.get("preferred_name")
            out.append(row)
        return out

    def upsert_contact_consent(
        self, match_assignment_id: str, participant_id: str, consented: bool, shared_contact: Optional[str]
    ) -> Dict[str, Any]:
        res = (
            self.client.table("contact_share_consents")
            .upsert(
                {
                    "match_assignment_id": match_assignment_id,
                    "participant_id": participant_id,
                    "consented": consented,
                    "shared_contact": shared_contact,
                    "updated_at": utc_now_iso(),
                },
                on_conflict="match_assignment_id,participant_id",
            )
            .execute()
        )
        return res.data[0]

    def get_contact_consents_for_match(self, match_assignment_id: str) -> List[Dict[str, Any]]:
        res = (
            self.client.table("contact_share_consents")
            .select("*")
            .eq("match_assignment_id", match_assignment_id)
            .execute()
        )
        return res.data

    def upsert_feedback(self, event_id: str, participant_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        res = (
            self.client.table("feedback")
            .upsert(
                {"event_id": event_id, "participant_id": participant_id, **payload},
                on_conflict="event_id,participant_id",
            )
            .execute()
        )
        return res.data[0]

    def list_feedback(self, event_id: str) -> List[Dict[str, Any]]:
        res = self.client.table("feedback").select("*").eq("event_id", event_id).order("created_at", desc=True).execute()
        return res.data

    def add_audit_log(
        self,
        event_id: Optional[str],
        actor_user_id: Optional[str],
        action: str,
        target_type: str,
        target_id: Optional[str],
        metadata: Dict[str, Any],
    ) -> None:
        self.client.table("admin_audit_logs").insert(
            {
                "event_id": event_id,
                "actor_user_id": actor_user_id,
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "metadata": metadata,
            }
        ).execute()

    def list_audit_logs(self, event_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        res = (
            self.client.table("admin_audit_logs")
            .select("*")
            .eq("event_id", event_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return res.data

    def purge_expired_raw_responses(self, now_iso: Optional[str] = None) -> int:
        cutoff = now_iso or utc_now_iso()
        expired = (
            self.client.table("personality_responses")
            .select("id")
            .is_("purged_at", "null")
            .lte("purge_after", cutoff)
            .execute()
        )
        if not expired.data:
            return 0
        ids = [r["id"] for r in expired.data]
        null_payload = {f"q{i}": None for i in range(1, 13)}
        null_payload["purged_at"] = cutoff
        self.client.table("personality_responses").update(null_payload).in_("id", ids).execute()
        return len(ids)


_repo_instance: Optional[Any] = None


def build_repository(settings: Optional[Settings] = None) -> Any:
    cfg = settings or get_settings()
    if cfg.database_backend == "sqlite":
        return SqliteRepository(cfg.sqlite_path)
    return SupabaseRepository(cfg.supabase_url, cfg.supabase_service_role_key)


def get_repo() -> Any:
    global _repo_instance
    if _repo_instance is None:
        _repo_instance = build_repository()
    return _repo_instance


def reset_repo(new_repo: Any = None) -> None:
    global _repo_instance
    _repo_instance = new_repo

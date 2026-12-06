"""
Development-only synthetic dataset generator: creates 60 fictional participants
with diverse Mini-IPIP scores, interests, conversation preferences, and languages.
Never run against production participant data.
"""
from __future__ import annotations

import random
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List

# Allow running directly as a script from repo root or supabase/
ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import SqliteRepository, build_repository  # noqa: E402
from app.services.personality import classify_archetype, score_mini_ipip  # noqa: E402

FIRST_NAMES = [
    "Aarav", "Maya", "Liam", "Sofia", "Zara", "Noah", "Ananya", "Lucas", "Priya", "Ethan",
    "Elena", "Rohan", "Chloe", "Mateo", "Nadia", "Oliver", "Kavya", "Julian", "Ines", "Arjun",
    "Clara", "Leo", "Meera", "Soren", "Amina", "Hugo", "Diya", "Felix", "Talia", "Kabir",
    "Hannah", "Daniel", "Rhea", "Samir", "Nora", "Vikram", "Freya", "Omar", "Isha", "Victor",
    "Lina", "Dev", "Camille", "Tariq", "Sana", "Marcus", "Anika", "Rafael", "Mira", "Theo",
    "Yara", "Siddharth", "Eva", "Kieran", "Noor", "Gabriel", "Tara", "Emil", "Leila", "Aditya",
]

LAST_NAMES = [
    "Sharma", "Patel", "Fernandez", "Lindqvist", "Nair", "Okafor", "Moreau", "Kulkarni",
    "Jensen", "Alvarez", "Rahman", "Kowalski", "Menon", "Costa", "Haddad", "Tanaka",
    "Bhatia", "Novak", "Iyer", "Rossi",
]

ORGS = [
    "National University", "City Tech Institute", "AIESEC Alumni Network",
    "GreenWave Studio", "Horizon Business School", "Metro Design Lab", None,
]

INTEREST_SLUGS = [
    "music", "movies-tv", "travel", "sports-fitness", "entrepreneurship",
    "technology-gaming", "psychology-philosophy", "art-photography", "books-literature",
    "food-cafe-hopping", "social-impact-volunteering", "fashion", "science-innovation",
    "personal-development", "culture-languages", "adventure-outdoor",
]

DEPTHS = ["lighthearted", "deep", "mix"]
INITIATIONS = ["initiate", "prefer_other", "depends"]
PACES = ["slow", "fast", "either"]
PARTNER_PREFS = ["similar", "different", "open"]
GOALS = ["new_friendships", "professional_networking", "new_perspectives", "comfort_zone", "having_fun"]
ENERGY_OPENNESS = ["yes", "no_preference", "prefer_similar"]
AVOID_KNOWN = ["yes", "no_preference"]

LANGUAGE_POOLS = [
    ["English"],
    ["English", "Hindi"],
    ["English", "Spanish"],
    ["English", "French"],
    ["English", "Tamil"],
    ["English", "Mandarin"],
]


def seed_60_participants(
    repo: Any,
    seed: int = 42,
    check_in_all: bool = True,
    opt_out_count: int = 4,
) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    event = repo.get_active_event("beyond-the-bio")
    created_list: List[Dict[str, Any]] = []

    for idx in range(60):
        first = FIRST_NAMES[idx]
        last = LAST_NAMES[idx % len(LAST_NAMES)]
        uid = str(uuid.UUID(int=10000 + idx))
        email = f"synthetic.{idx + 1:02d}@example.com"
        opt_out = idx >= (60 - opt_out_count)

        langs = list(LANGUAGE_POOLS[idx % len(LANGUAGE_POOLS)])
        p = repo.create_participant(
            payload={
                "event_id": event["id"],
                "user_id": uid,
                "full_name": f"{first} {last}",
                "preferred_name": first,
                "email": email,
                "is_18_plus": True,
                "organisation": ORGS[idx % len(ORGS)],
                "preferred_languages": langs,
            },
            consents={
                "code_of_conduct_accepted": True,
                "consent_personality_profiling": not opt_out,
                "consent_share_interests": True if idx % 10 != 0 else False,
                "privacy_notice_version": event["privacy_notice_version"],
            },
        )

        prefs = {
            "conversation_depth": DEPTHS[idx % len(DEPTHS)],
            "initiation_style": INITIATIONS[(idx + 1) % len(INITIATIONS)],
            "conversation_pace": PACES[(idx + 2) % len(PACES)],
            "partner_preference": PARTNER_PREFS[idx % len(PARTNER_PREFS)],
            "event_goal": GOALS[idx % len(GOALS)],
            "different_energy_openness": ENERGY_OPENNESS[idx % len(ENERGY_OPENNESS)],
            "talk_for_hours_topic": f"Stories about {INTEREST_SLUGS[idx % len(INTEREST_SLUGS)].replace('-', ' ')}",
            "avoid_known_people": AVOID_KNOWN[idx % len(AVOID_KNOWN)],
            "private_organiser_note": None,
            "bucket_list": "Visit an independent bookshop café in every continent",
            "unpopular_opinion": "Decaf espresso can still be delicious",
            "surprising_fact": "Played in a youth jazz ensemble",
            "three_words": "Curious, warm, caffeinated",
        }
        repo.upsert_preferences(p["id"], prefs)

        chosen_slugs = rng.sample(INTEREST_SLUGS, 3)
        repo.set_participant_interests(p["id"], chosen_slugs)

        if not opt_out:
            answers = {f"q{q}": rng.randint(1, 5) for q in range(1, 13)}
            scores = score_mini_ipip(answers)
            arch, _ = classify_archetype(
                scores["extraversion_norm"],
                scores["agreeableness_norm"],
                scores["intellect_norm"],
                preferences=prefs,
            )
            repo.upsert_personality_responses(p["id"], answers, retention_days=30)
            repo.upsert_personality_profile(
                p["id"],
                {
                    "profile_mode": "personality",
                    **scores,
                    "computed_archetype": arch,
                    "displayed_archetype": arch,
                    "archetype_hidden": False,
                },
            )
        else:
            repo.upsert_personality_profile(
                p["id"],
                {
                    "profile_mode": "interests_only",
                    "computed_archetype": "Interests-Driven Explorer",
                    "displayed_archetype": "Interests-Driven Explorer",
                    "archetype_hidden": False,
                },
            )

        status = "checked_in" if check_in_all else "assessed"
        repo.update_participant(p["id"], {"checked_in": check_in_all, "status": status})
        created_list.append(repo.get_participant_by_id(p["id"]))

    return created_list


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Seed 60 synthetic participants into local SQLite or configured backend.")
    parser.add_argument("--sqlite", default=str(BACKEND_DIR / "local_dev.sqlite3"), help="Path to SQLite DB")
    args = parser.parse_args()

    repo = SqliteRepository(args.sqlite)
    created = seed_60_participants(repo)
    print(f"Seeded {len(created)} synthetic participants into {args.sqlite}")

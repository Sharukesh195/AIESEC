from typing import Any, Optional


def purge_expired_personality_responses(repo: Any, now_iso: Optional[str] = None) -> int:
    """Clears raw q1..q12 answers whose retention window has expired."""
    return repo.purge_expired_raw_responses(now_iso=now_iso)

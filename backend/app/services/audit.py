from typing import Any, Dict, Optional


def record_audit(
    repo: Any,
    event_id: Optional[str],
    actor_user_id: Optional[str],
    action: str,
    target_type: str,
    target_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    repo.add_audit_log(
        event_id=event_id,
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        metadata=metadata or {},
    )

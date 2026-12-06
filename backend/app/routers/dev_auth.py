"""
Development/Test-only local JWT helper for offline E2E verification without external Supabase Auth.
Never mounted when APP_ENV == 'production' or DATABASE_BACKEND == 'supabase'.
"""
from datetime import datetime, timedelta, timezone
import uuid
import jwt
from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr

from app.config import Settings, get_settings
from app.db import get_repo

router = APIRouter(prefix="/api/dev-auth", tags=["dev-auth"])


class DevLoginRequest(BaseModel):
    email: EmailStr
    role: str = "participant"


@router.post("/token")
def issue_dev_token(payload: DevLoginRequest, settings: Settings = Depends(get_settings)):
    repo = get_repo()
    email_norm = str(payload.email).strip().lower()
    # Deterministic UUID v5 from email so repeated sign-ins map to the same user
    uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"beyond-the-bio:{email_norm}"))
    role = payload.role if payload.role in ("participant", "organiser", "admin") else "participant"
    if role in ("organiser", "admin"):
        repo.set_user_role(uid, role)

    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": uid,
            "email": email_norm,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=12)).timestamp()),
        },
        settings.supabase_jwt_secret,
        algorithm="HS256",
    )
    return {"access_token": token, "user": {"id": uid, "email": email_norm, "role": repo.get_user_role(uid)}}

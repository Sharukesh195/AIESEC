"""
Authentication and server-enforced Role-Based Access Control (RBAC).
Verifies Supabase JWTs (HS256 via SUPABASE_JWT_SECRET or Supabase Auth introspection).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings
from app.db import get_repo

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthenticatedUser:
    user_id: str
    email: str
    role: str


def decode_jwt_token(token: str, settings: Settings) -> dict:
    if not settings.supabase_jwt_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication secret is not configured on the server.",
        )
    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Please sign in again.")
    except jwt.InvalidTokenError:
        # Fallback: if using Supabase asymmetric keys / remote verification in production
        if settings.database_backend == "supabase" and settings.supabase_url and settings.supabase_service_role_key:
            repo = get_repo()
            try:
                user_resp = repo.client.auth.get_user(token)
                if user_resp and user_resp.user:
                    return {"sub": str(user_resp.user.id), "email": user_resp.user.email or ""}
            except Exception:
                pass
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    payload = decode_jwt_token(credentials.credentials, settings)
    user_id = payload.get("sub")
    email = payload.get("email") or ""
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing subject identity.")

    repo = get_repo()
    role = repo.get_user_role(user_id)
    return AuthenticatedUser(user_id=user_id, email=email, role=role)


def require_organiser(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    if user.role not in ("organiser", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organiser privileges are required to access this resource.",
        )
    return user

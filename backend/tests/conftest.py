import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict

import jwt
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import Settings, get_settings  # noqa: E402
from app.db import SqliteRepository, reset_repo  # noqa: E402
from app.main import app  # noqa: E402

TEST_JWT_SECRET = "test-only-hs256-secret-key-beyond-the-bio"


def make_test_token(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "email": email,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=2)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


@pytest.fixture()
def test_repo(tmp_path):
    db_file = tmp_path / "test_beyond_the_bio.sqlite3"
    repo = SqliteRepository(str(db_file))
    reset_repo(repo)
    yield repo
    reset_repo(None)


@pytest.fixture()
def client(test_repo, tmp_path):
    def override_settings():
        return Settings(
            app_env="test",
            database_backend="sqlite",
            sqlite_path=str(tmp_path / "test_beyond_the_bio.sqlite3"),
            supabase_jwt_secret=TEST_JWT_SECRET,
            allowed_origins="http://localhost:5173",
            raw_response_retention_days=30,
        )

    app.dependency_overrides[get_settings] = override_settings
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def auth_headers(user_id: str, email: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {make_test_token(user_id, email)}"}

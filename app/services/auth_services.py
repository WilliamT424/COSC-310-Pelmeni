import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv

from app.repositories import user_repositories
from app.services.passwords import verify_password

load_dotenv()

SECRET_KEY = os.environ["JWT_SECRET_KEY"]
ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(minutes=30)


def authenticate_user(email: str, password: str) -> dict | None:
    """The stored user for a correct email and password of an active account, else None."""
    user = user_repositories.get_user_by_email(email)

    if user is None or user.get("status") is False:
        return None

    hashed_password = user.get("hashed_password")
    if not hashed_password or not verify_password(password, hashed_password):
        return None

    return user


def create_access_token(user_id: int) -> str:
    token_data = {"sub": str(user_id), "exp": datetime.now(timezone.utc) + TOKEN_LIFETIME}
    return jwt.encode(token_data, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]})

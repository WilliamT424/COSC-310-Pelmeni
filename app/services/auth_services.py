import jwt
import os
from app.repositories.user_repositories import read_all_users_json_file
from datetime import datetime, timedelta, timezone

from app.services.passwords import verify_password
from dotenv import load_dotenv


def get_user_by_email(email: str):
    users = read_all_users_json_file()

    for user in users:
        if user["email"] == email:
            return user
    return None

def authenticate_user(email: str, password: str):
    user = get_user_by_email(email)

    if user is None:
        return None

    if user.get("status") is False:
        return None

    hashed_password = user.get("hashed_password")

    if not hashed_password:
        return None

    if not verify_password(password, hashed_password):
        return None

    return user

load_dotenv()

SECRET_KEY = os.environ["JWT_SECRET_KEY"]

def create_access_token(user_id: int) -> str:

    expiration = datetime.now(timezone.utc) + timedelta(minutes=30)

    token_data = {
        "sub": str(user_id),
        "exp": expiration
    }

    token = jwt.encode(token_data, SECRET_KEY, algorithm="HS256")

    return token


def decode_access_token(token: str):
    data = jwt.decode(
        token,
        SECRET_KEY,
        algorithms=["HS256"],
        options={"require": ["sub", "exp"]}
    )

    return data

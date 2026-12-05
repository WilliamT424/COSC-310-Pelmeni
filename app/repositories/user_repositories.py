import json
from pathlib import Path

from app.repositories.json_storage import atomic_write_json


current_dir = Path(__file__).resolve().parent.parent.parent
USERS_FILE = current_dir / "data" / "users.json"
USER_ROLES = {"customer", "restaurant-owner", "admin"}


def _normalize_user(record: dict) -> dict:
    """Read legacy customer rows as users while writing the new user shape."""
    user = dict(record)
    if "userId" not in user and "customerId" in user:
        user["userId"] = user.pop("customerId")
    user.setdefault("role", "customer")
    if user["role"] not in USER_ROLES:
        raise ValueError(f"Unsupported user role: {user['role']}")
    return user


def read_all_users_json_file(file_path=None) -> list[dict]:
    with open(file_path or USERS_FILE, "r") as file:
        return [_normalize_user(user) for user in json.load(file)]


def read_user_json_file(user_id: int, file_path=None) -> list[dict]:
    return [user for user in read_all_users_json_file(file_path) if user["userId"] == user_id]


def write_user_json_file(user_id: int, user_data, file_path=None) -> bool:
    if hasattr(user_data, "model_dump"):
        user_data = user_data.model_dump()
    user_data = _normalize_user(user_data)
    user_data["userId"] = user_id

    target = file_path or USERS_FILE
    users = read_all_users_json_file(target)
    existing = next((user for user in users if user["userId"] == user_id), None)
    if existing is None:
        users.append(user_data)
    else:
        existing.update(user_data)
    atomic_write_json(users, target)
    return True

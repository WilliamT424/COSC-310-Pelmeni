from collections.abc import Callable

from app.repositories.json_storage import DATA_DIR, CorruptDataError, JsonStore, next_id

USERS_FILE = DATA_DIR / "users.json"
USER_ROLES = {"customer", "restaurant-owner", "admin"}
_store = JsonStore()


class EmailTaken(Exception):
    pass


def _normalize_user(record: dict) -> dict:
    """Read legacy customer rows as users while writing the new user shape."""
    user = dict(record)
    if "userId" not in user and "customerId" in user:
        user["userId"] = user.pop("customerId")
    user.setdefault("role", "customer")
    if user["role"] not in USER_ROLES:
        raise CorruptDataError(f"Unsupported user role: {user['role']}")
    return user


# File paths are resolved at call time so tests can point USERS_FILE at a temp copy
def read_users_file(file_path=None) -> list[dict]:
    return [_normalize_user(user) for user in _store.read(file_path or USERS_FILE)]


def write_users_file(data, file_path=None):
    _store.write(data, file_path or USERS_FILE)


def _find(users: list[dict], user_id: int) -> dict | None:
    return next((u for u in users if u["userId"] == user_id), None)


def _find_by_email(users: list[dict], email: str) -> dict | None:
    # Email addresses are compared without regard to case or surrounding spaces
    wanted = email.strip().casefold()
    return next((u for u in users if u["email"].strip().casefold() == wanted), None)


def get_user(user_id: int) -> dict | None:
    return _find(read_users_file(), user_id)


def get_user_by_email(email: str) -> dict | None:
    return _find_by_email(read_users_file(), email)


def add_user(user_data: dict) -> dict:
    """Store a new user under the next free id. Raises EmailTaken."""
    with _store.lock:
        users = read_users_file()
        if _find_by_email(users, user_data["email"]) is not None:
            raise EmailTaken(user_data["email"])
        user = {**user_data, "userId": next_id(users, "userId")}
        users.append(user)
        write_users_file(users)
        return user


def modify_user(user_id: int, change: Callable[[dict], None]) -> dict | None:
    """Apply `change` to a stored user and save. Nothing is saved if it raises.

    Returns None if the user doesn't exist. Raises EmailTaken if the change takes another
    user's email address.
    """
    with _store.lock:
        users = read_users_file()
        user = _find(users, user_id)
        if user is None:
            return None
        previous_email = user.get("email")
        change(user)
        if user.get("email") != previous_email:
            others = [u for u in users if u["userId"] != user_id]
            if _find_by_email(others, user["email"]) is not None:
                raise EmailTaken(user["email"])
        write_users_file(users)
        return user

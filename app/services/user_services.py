from app.repositories.user_repositories import (
    read_all_users_json_file,
    read_user_json_file,
    write_user_json_file,
)
from app.schemas.user import Address, User, UserCreate
from app.services.admin_services import load_admin
from app.services.customer_services import create_customer, load_customer, update_delivery_address
from app.services.passwords import hash_password
from app.services.restaurant_owner_services import load_restaurant_owner


class DuplicateEmail(Exception):
    pass


_USER_LOADERS = {
    "customer": load_customer,
    "restaurant-owner": load_restaurant_owner,
    "admin": load_admin,
}


def _load_user(record: dict) -> User:
    return _USER_LOADERS[record.get("role", "customer")](record)


def register_new_user(user_data: UserCreate):
    users = read_all_users_json_file()
    if any(user["email"] == user_data.email for user in users):
        return "Please update your existing account instead of creating a new one."

    user_id = max((user["userId"] for user in users), default=0) + 1
    user = create_customer(user_id, user_data)
    record = user.model_dump()
    record["hashed_password"] = hash_password(user_data.password)
    write_user_json_file(user.userId, record)
    return user


def get_user(user_id: int) -> User | None:
    users = read_user_json_file(user_id)
    return _load_user(users[0]) if users else None


def update_user(user_id: int, updates: dict) -> User | None:
    users = read_user_json_file(user_id)
    if not users:
        return None

    if "email" in updates:
        all_users = read_all_users_json_file()
        if any(
            user["email"] == updates["email"] and user["userId"] != user_id
            for user in all_users
        ):
            raise DuplicateEmail("An account with this email already exists")

    user = dict(users[0])

    if "email" in updates:
        if any(
            existing["email"] == updates["email"]
            and existing["userId"] != user_id
            for existing in read_all_users_json_file()
        ):
            raise DuplicateEmail("An account with this email already exists")

    address_changes = {
        key: value
        for key, value in updates.items()
        if key in Address.model_fields
    }

    if address_changes:
        if user.get("role", "customer") != "customer":
            raise ValueError("Only customers have a delivery address")
        update_delivery_address(user, address_changes)

    user.update({
        key: updates[key]
        for key in ("name", "email")
        if key in updates
    })

    updated = _load_user(user)
    write_user_json_file(user_id, user)
    return updated


def deactivate_user(user_id: int) -> User | None:
    users = read_user_json_file(user_id)
    if not users:
        return None

    user = users[0]
    user["status"] = False
    write_user_json_file(user_id, user)
    return _load_user(user)
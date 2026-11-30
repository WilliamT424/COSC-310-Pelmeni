from app.repositories.user_repositories import (
    read_all_users_json_file,
    read_user_json_file,
    write_user_json_file,
)
from app.schemas.user import Address, User, UserCreate, UserUpdate
from app.schemas.user import UserRole
from app.services.passwords import hash_password


def create_user(
    user_data: UserCreate,
    address: Address,
    status: bool = True,
    role: UserRole = "customer",
) -> User:
    users = read_all_users_json_file()
    user_id = max((user["userId"] for user in users), default=0) + 1
    return User(
        userId=user_id,
        name=user_data.name,
        email=user_data.email,
        deliveryAddress=address,
        status=status,
        role=role,
    )


def create_address(street: str, city: str, province: str, postal_code: str, country: str) -> Address:
    return Address(
        street=street,
        city=city,
        province=province,
        postal_code=postal_code,
        country=country,
    )


def register_new_user(user_data: UserCreate):
    users = read_all_users_json_file()
    if any(user["email"] == user_data.email for user in users):
        return "Please update your existing account instead of creating a new one."

    address = create_address(
        user_data.street,
        user_data.city,
        user_data.province,
        user_data.postal_code,
        user_data.country,
    )
    user = create_user(user_data, address)
    record = user.model_dump()
    record["hashed_password"] = hash_password(user_data.password)
    write_user_json_file(user.userId, record)
    return user


def get_user(user_id: int) -> User | None:
    users = read_user_json_file(user_id)
    return User(**users[0]) if users else None


def update_user(user_id: int, updates: dict) -> User | None:
    users = read_user_json_file(user_id)
    if not users:
        return None

    user = users[0]
    for key, value in updates.items():
        if key in {"street", "city", "province", "postal_code", "country"}:
            user["deliveryAddress"][key] = value
        else:
            user[key] = value

    write_user_json_file(user_id, user)
    return User(**user)


def deactivate_user(user_id: int) -> User | None:
    users = read_user_json_file(user_id)
    if not users:
        return None

    user = users[0]
    user["status"] = False
    write_user_json_file(user_id, user)
    return User(**user)

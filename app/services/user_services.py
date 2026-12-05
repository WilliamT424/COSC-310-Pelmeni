from app.errors import ConflictError, InvalidRequestError, NotFoundError
from app.repositories import user_repositories
from app.schemas.user import Address, Customer, User, UserCreate
from app.services.admin_services import load_admin
from app.services.customer_services import create_customer, load_customer, update_delivery_address
from app.services.passwords import hash_password
from app.services.restaurant_owner_services import load_restaurant_owner


class UserNotFound(NotFoundError):
    pass


class DuplicateEmail(ConflictError):
    """Another user already uses this email address."""


class AddressNotSupported(InvalidRequestError):
    pass


_USER_LOADERS = {
    "customer": load_customer,
    "restaurant-owner": load_restaurant_owner,
    "admin": load_admin,
}


def _load_user(record: dict) -> User:
    return _USER_LOADERS[record.get("role", "customer")](record)


def register_new_user(user_data: UserCreate) -> User:
    """Register a customer. Public registration never assigns any other role."""
    # The repository assigns the real id when the record is added
    record = create_customer(0, user_data).model_dump()
    record["hashed_password"] = hash_password(user_data.password)
    try:
        return _load_user(user_repositories.add_user(record))
    except user_repositories.EmailTaken as error:
        raise DuplicateEmail("Please update your existing account instead of creating a new one.") from error


def get_user(user_id: int) -> User | None:
    record = user_repositories.get_user(user_id)
    return _load_user(record) if record is not None else None


def find_active_customer(customer_id: int) -> Customer | None:
    """The user, if they exist, have the customer role and are active."""
    user = get_user(customer_id)
    if user is None or user.role != "customer" or not user.status:
        return None
    return user


def _modify(user_id: int, change) -> User:
    def change_and_validate(record: dict):
        change(record)
        _load_user(record)  # validate before persisting

    try:
        record = user_repositories.modify_user(user_id, change_and_validate)
    except user_repositories.EmailTaken as error:
        raise DuplicateEmail("Another account already uses this email address.") from error
    if record is None:
        raise UserNotFound("User not found")
    return _load_user(record)


def update_user(user_id: int, changes: dict) -> User:
    address_changes = {key: value for key, value in changes.items() if key in Address.model_fields}

    def apply(record: dict):
        if address_changes:
            if record["role"] != "customer":
                raise AddressNotSupported("Only customers have a delivery address")
            update_delivery_address(record, address_changes)
        record.update({key: changes[key] for key in ("name", "email") if key in changes})

    return _modify(user_id, apply)


def deactivate_user(user_id: int) -> User:
    return _modify(user_id, lambda record: record.update(status=False))

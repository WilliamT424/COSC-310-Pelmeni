from app.errors import ConflictError, NotFoundError
from app.repositories import customer_repositories
from app.schemas.customer import Address, Customer, CustomerCreate
from app.services.passwords import hash_password

ADDRESS_FIELDS = set(Address.model_fields)


class CustomerNotFound(NotFoundError):
    pass


class DuplicateEmail(ConflictError):
    """Another customer already uses this email address."""


def register_new_customer(new_customer: CustomerCreate) -> Customer:
    record = {
        "name": new_customer.name,
        "email": new_customer.email,
        "deliveryAddress": new_customer.model_dump(include=ADDRESS_FIELDS),
        "status": True,
        "hashed_password": hash_password(new_customer.password),
    }
    try:
        return Customer(**customer_repositories.add_customer(record))
    except customer_repositories.EmailTaken as error:
        raise DuplicateEmail("Please update your existing account instead of creating a new one.") from error


def retrieve_customer(customer_id: int) -> Customer | None:
    record = customer_repositories.get_customer(customer_id)
    return Customer(**record) if record is not None else None


def _modify(customer_id: int, change) -> Customer:
    def change_and_validate(record: dict):
        change(record)
        Customer(**record)  # validate before persisting

    try:
        record = customer_repositories.modify_customer(customer_id, change_and_validate)
    except customer_repositories.EmailTaken as error:
        raise DuplicateEmail("Another account already uses this email address.") from error
    if record is None:
        raise CustomerNotFound("Customer not found")
    return Customer(**record)


def update_customer(customer_id: int, changes: dict) -> Customer:
    def apply(record: dict):
        for key, value in changes.items():
            target = record["deliveryAddress"] if key in ADDRESS_FIELDS else record
            target[key] = value

    return _modify(customer_id, apply)


def deactivate_customer(customer_id: int) -> Customer:
    return _modify(customer_id, lambda record: record.update(status=False))

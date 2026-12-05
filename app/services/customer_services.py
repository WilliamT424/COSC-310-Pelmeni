from app.errors import NotFoundError
from app.schemas.user import Address, Customer, UserCreate


class CustomerNotFound(NotFoundError):
    pass


def create_customer(user_id: int, data: UserCreate, status: bool = True) -> Customer:
    return Customer(
        userId=user_id,
        name=data.name,
        email=data.email,
        deliveryAddress=Address.model_validate(data.model_dump()),
        status=status,
    )


def load_customer(record: dict) -> Customer:
    return Customer.model_validate(record)


def update_delivery_address(record: dict, changes: dict) -> None:
    record["deliveryAddress"] = {**record["deliveryAddress"], **changes}

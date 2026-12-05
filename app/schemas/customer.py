from pydantic import BaseModel, Field

from app.schemas.common import Email, PartialUpdate


class Address(BaseModel):
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    province: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)


class Customer(BaseModel):
    """A stored customer, without the password hash. Email format is checked on input only."""
    customerId: int
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    deliveryAddress: Address
    status: bool


class CustomerCreate(Address):
    name: str = Field(min_length=1)
    email: Email
    password: str = Field(min_length=8)


class CustomerUpdate(PartialUpdate):
    name: str | None = Field(default=None, min_length=1)
    email: Email | None = None
    street: str | None = Field(default=None, min_length=1)
    city: str | None = Field(default=None, min_length=1)
    province: str | None = Field(default=None, min_length=1)
    postal_code: str | None = Field(default=None, min_length=1)
    country: str | None = Field(default=None, min_length=1)

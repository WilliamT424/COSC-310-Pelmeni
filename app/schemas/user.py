from typing import Annotated, Literal

from pydantic import BaseModel, Field, PositiveInt

from app.schemas.common import Email, PartialUpdate

UserRole = Literal["customer", "restaurant-owner", "admin"]


class Address(BaseModel):
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    province: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)


class Account(BaseModel):
    """A stored account, without the password hash. Email format is checked on input only."""
    userId: int
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    status: bool


class Customer(Account):
    role: Literal["customer"] = "customer"
    deliveryAddress: Address


class RestaurantOwner(Account):
    role: Literal["restaurant-owner"] = "restaurant-owner"
    restaurant_id: PositiveInt


class Admin(Account):
    role: Literal["admin"] = "admin"


User = Annotated[Customer | RestaurantOwner | Admin, Field(discriminator="role")]


class UserCreate(Address):
    name: str = Field(min_length=1)
    email: Email
    password: str = Field(min_length=8)


class UserUpdate(PartialUpdate):
    name: str | None = Field(default=None, min_length=1)
    email: Email | None = None
    street: str | None = Field(default=None, min_length=1)
    city: str | None = Field(default=None, min_length=1)
    province: str | None = Field(default=None, min_length=1)
    postal_code: str | None = Field(default=None, min_length=1)
    country: str | None = Field(default=None, min_length=1)

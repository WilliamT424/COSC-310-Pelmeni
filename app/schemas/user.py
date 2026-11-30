from typing import Literal

from pydantic import BaseModel, Field


UserRole = Literal["customer", "restaurant-owner", "admin"]


class Address(BaseModel):
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    province: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)


class User(BaseModel):
    userId: int
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    deliveryAddress: Address
    status: bool
    role: UserRole = "customer"


class UserCreate(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    password: str = Field(min_length=8)
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    province: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    email: str | None = Field(default=None, min_length=1)
    street: str | None = Field(default=None, min_length=1)
    city: str | None = Field(default=None, min_length=1)
    province: str | None = Field(default=None, min_length=1)
    postal_code: str | None = Field(default=None, min_length=1)
    country: str | None = Field(default=None, min_length=1)

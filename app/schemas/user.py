from typing import Annotated, Literal

from pydantic import BaseModel, Field, PositiveInt, model_validator

UserRole = Literal["customer", "restaurant-owner", "admin"]

class Address(BaseModel):
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    province: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)


class Account(BaseModel):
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
    
    @model_validator(mode="after")
    def provided_fields_must_not_be_null(self):
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

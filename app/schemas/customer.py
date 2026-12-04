from pydantic import BaseModel, Field, model_validator


class Address(BaseModel):
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    province: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)

class Customer(BaseModel):
    customerId: int
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    deliveryAddress: Address = Field(...)
    status: bool = Field(...)

class CustomerCreate(BaseModel):

    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    password: str = Field(min_length=8)
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    province: str = Field(min_length=1)
    postal_code: str = Field(min_length=1)
    country: str = Field(min_length=1)

class CustomerUpdate(BaseModel):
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


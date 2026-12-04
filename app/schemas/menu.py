from pydantic import BaseModel, Field, model_validator


class menuItem(BaseModel):
    id: int
    name: str
    description: str
    price: float
    available: bool


class menu(BaseModel):
    id: int
    restaurant_id: int
    name: str
    items: list[menuItem]


class MenuItemCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    price: float = Field(ge=0)
    available: bool = True


class MenuItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    price: float | None = Field(default=None, ge=0)
    available: bool | None = None

    @model_validator(mode="after")
    def provided_fields_must_not_be_null(self):
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

from pydantic import BaseModel, Field

from app.schemas.common import PartialUpdate


class MenuItem(BaseModel):
    id: int
    name: str
    description: str
    price: float
    available: bool


class Menu(BaseModel):
    id: int
    restaurant_id: int
    name: str
    items: list[MenuItem]


class MenuItemCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    price: float = Field(ge=0)
    available: bool = True


class MenuItemUpdate(PartialUpdate):
    name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    price: float | None = Field(default=None, ge=0)
    available: bool | None = None

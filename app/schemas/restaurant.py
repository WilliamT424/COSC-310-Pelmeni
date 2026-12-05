from pydantic import BaseModel, Field

from app.schemas.common import PartialUpdate


class RestaurantCreate(BaseModel):
    """Request body for creating a restaurant. The id is assigned by the server."""
    name: str = Field(min_length=1)
    rating: float = Field(ge=0, le=5)
    cuisine: str = Field(min_length=1)
    deliveryTime: int = Field(ge=0, description="Delivery time in minutes")


class Restaurant(RestaurantCreate):
    """A stored restaurant."""
    id: int


class RestaurantUpdate(PartialUpdate):
    name: str | None = Field(default=None, min_length=1)
    rating: float | None = Field(default=None, ge=0, le=5)
    cuisine: str | None = Field(default=None, min_length=1)
    deliveryTime: int | None = Field(default=None, ge=0, description="Delivery time in minutes")

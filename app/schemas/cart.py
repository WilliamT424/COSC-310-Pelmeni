from pydantic import BaseModel, Field

MAX_ITEM_QUANTITY = 99  # business rule: most units of a single menu item per cart and order


class CartItemCreate(BaseModel):
    restaurant_id: int
    menu_id: int
    menu_item_id: int
    quantity: int = Field(gt=0, le=MAX_ITEM_QUANTITY)


class CartItem(BaseModel):
    """A line of a cart or order. No upper bound here so that older stored data stays readable."""
    menu_item_id: int
    menu_id: int
    name: str
    price: float
    quantity: int = Field(gt=0)


class Cart(BaseModel):
    id: int
    customer_id: int = Field(serialization_alias="customerId")
    restaurant_id: int
    items: list[CartItem] = Field(default_factory=list)
    subtotal: float | None = None
    total: float | None = None


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0, le=MAX_ITEM_QUANTITY)

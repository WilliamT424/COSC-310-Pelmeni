from decimal import Decimal
from pydantic import BaseModel


class RestaurantRevenue(BaseModel):
    restaurant_id: int
    restaurant_name: str
    revenue: Decimal


class RevenueReport(BaseModel):
    revenue_by_restaurant: list[RestaurantRevenue]


class OrderedMenuItem(BaseModel):
    restaurant_id: int
    menu_id: int
    menu_item_id: int
    name: str
    quantity_ordered: int


class MostOrderedItemsReport(BaseModel):
    most_ordered_items: list[OrderedMenuItem]


class OrderStatusReport(BaseModel):
    order_counts: dict[str, int]

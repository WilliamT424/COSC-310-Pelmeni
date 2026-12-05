from typing import Literal

from pydantic import BaseModel, PositiveInt


class DriverAssignment(BaseModel):
    driver_id: PositiveInt


class DeliveryProgress(BaseModel):
    status: Literal["out_for_delivery"]


class Delivery(BaseModel):
    order_id: int
    driver_id: int | None = None
    status: Literal["pending", "assigned", "out_for_delivery", "delivered"]


class DeliveryOrderSummary(BaseModel):
    orderId: int
    restaurant_name: str
    status: str

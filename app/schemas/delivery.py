from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, PositiveInt


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"


class DriverAssignment(BaseModel):
    driver_id: PositiveInt


class DeliveryProgress(BaseModel):
    status: Literal["out_for_delivery"]


class Delivery(BaseModel):
    order_id: int
    driver_id: int | None = None
    status: DeliveryStatus


class DeliveryOrderSummary(BaseModel):
    orderId: int
    restaurant_name: str
    status: str

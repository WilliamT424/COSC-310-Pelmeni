from fastapi import APIRouter, Depends

from app.dependencies.dependencies import (
    require_customer_history_access, require_order_access, require_order_status_access,
)
from app.error_handlers import storage_failure
from app.schemas.order import Order, OrdersResponse, OrderStatus
from app.services import order_services

router = APIRouter(tags=["Orders"])

ORDER_ERRORS = {401: {"description": "Not authenticated"},
                403: {"description": "Order access is not permitted"},
                404: {"description": "Order not found"}}


@router.get(
    "/orders/{order_id}",
    response_model=Order,
    summary="Retrieve an order",
    description="Customers can retrieve their own orders, restaurant owners the orders for their restaurant, "
                "and administrators any order.",
    responses=ORDER_ERRORS,
)
def get_order(order: dict = Depends(require_order_access)):
    return order


@router.get(
    "/customers/{customer_id}/orders",
    response_model=OrdersResponse,
    summary="Retrieve a customer's orders",
    description="Returns all orders associated with a customer. Available to that customer and administrators.",
    dependencies=[Depends(require_customer_history_access)],
)
def get_customer_orders(customer_id: int):
    return {"orders": order_services.retrieve_customer_orders(customer_id)}


@router.patch(
    "/orders/{order_id}/status",
    response_model=Order,
    summary="Update an order's status",
    description="Customers may only cancel their own orders.",
    responses={**ORDER_ERRORS, 409: {"description": "Invalid status transition"},
               422: {"description": "Unknown status"}},
    dependencies=[Depends(require_order_status_access)],
)
def update_order_status(order_id: int, new_status: OrderStatus):
    with storage_failure("Unable to save the order update."):
        return order_services.update_order_status(order_id, new_status)

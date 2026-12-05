from fastapi import APIRouter, Depends

from app.dependencies.dependencies import get_current_user, require_customer_ownership
from app.error_handlers import storage_failure
from app.schemas.customer import Customer
from app.schemas.order import Order, OrdersResponse, OrderStatus
from app.services import order_services

router = APIRouter(tags=["Orders"])

ORDER_ERRORS = {401: {"description": "Not authenticated"},
                403: {"description": "The order belongs to another customer"},
                404: {"description": "Order not found"}}


@router.get(
    "/orders/{order_id}",
    response_model=Order,
    summary="Retrieve an order",
    description="Returns a single order by its ID. Only the customer who placed the order can retrieve it.",
    responses=ORDER_ERRORS,
)
def get_order(order_id: int, customer: Customer = Depends(get_current_user)):
    return order_services.retrieve_order_for_customer(order_id, customer.customerId)


@router.get(
    "/customers/{customer_id}/orders",
    response_model=OrdersResponse,
    summary="Retrieve a customer's orders",
    description="Returns all orders associated with a customer.",
    dependencies=[Depends(require_customer_ownership)],
)
def get_customer_orders(customer_id: int):
    return {"orders": order_services.retrieve_customer_orders(customer_id)}


@router.patch(
    "/orders/{order_id}/status",
    response_model=Order,
    summary="Update an order's status",
    responses={**ORDER_ERRORS, 409: {"description": "Invalid status transition"},
               422: {"description": "Unknown status"}},
)
def update_order_status(order_id: int, new_status: OrderStatus, customer: Customer = Depends(get_current_user)):
    with storage_failure("Unable to save the order update."):
        return order_services.update_order_status(order_id, customer.customerId, new_status)

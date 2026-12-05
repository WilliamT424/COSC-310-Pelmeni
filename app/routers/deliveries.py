from fastapi import APIRouter, Depends, HTTPException

from app.dependencies.dependencies import (
    check_order_access, require_order_access, require_order_management, require_role,
)
from app.error_handlers import storage_failure
from app.schemas.delivery import Delivery, DeliveryOrderSummary, DeliveryProgress, DriverAssignment
from app.services import delivery_services, order_services

router = APIRouter(
    tags=["Delivery"],
    responses={403: {"description": "Order access is not permitted"},
               404: {"description": "Order or delivery not found"},
               409: {"description": "Not allowed in the current state"}},
)

DELIVERY_PATH = "/orders/{order_id}/delivery"
SAVE_FAILED = "Unable to save the delivery update."
# Changing a delivery needs access to the order and a managing role
MANAGE = [Depends(require_order_access), Depends(require_order_management)]


@router.get("/deliveries", response_model=list[DeliveryOrderSummary], summary="Delivery queue")
def list_delivery_orders(
    order_id: int | None = None,
    current_user: dict = Depends(require_role("admin", "restaurant-owner")),
):
    if order_id is not None:
        order = order_services.retrieve_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        check_order_access(order, current_user)
        return [order]
    return delivery_services.list_delivery_queue(current_user)


@router.post(DELIVERY_PATH, response_model=Delivery, status_code=201, dependencies=MANAGE)
def create_delivery(order_id: int):
    with storage_failure(SAVE_FAILED):
        return delivery_services.create_delivery(order_id)


@router.get(DELIVERY_PATH, response_model=Delivery, dependencies=[Depends(require_order_access)])
def retrieve_delivery(order_id: int):
    return delivery_services.retrieve_delivery(order_id)


@router.patch(f"{DELIVERY_PATH}/driver", response_model=Delivery, dependencies=MANAGE)
def assign_driver(order_id: int, assignment: DriverAssignment):
    with storage_failure(SAVE_FAILED):
        return delivery_services.assign_driver(order_id, assignment.driver_id)


@router.patch(f"{DELIVERY_PATH}/status", response_model=Delivery, dependencies=MANAGE)
def dispatch_delivery(order_id: int, progress: DeliveryProgress):
    # The request body only admits "out_for_delivery"
    with storage_failure(SAVE_FAILED):
        return delivery_services.dispatch_delivery(order_id)


@router.post(f"{DELIVERY_PATH}/complete", response_model=Delivery, dependencies=MANAGE)
def complete_delivery(order_id: int):
    with storage_failure(SAVE_FAILED):
        return delivery_services.complete_delivery(order_id)

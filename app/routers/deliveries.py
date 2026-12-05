from fastapi import APIRouter, Depends

from app.dependencies.dependencies import get_current_user
from app.error_handlers import storage_failure
from app.schemas.customer import Customer
from app.schemas.delivery import Delivery, DeliveryProgress, DriverAssignment
from app.services import delivery_services

router = APIRouter(
    prefix="/orders/{order_id}/delivery",
    tags=["Delivery"],
    responses={403: {"description": "The order belongs to another customer"},
               404: {"description": "Order or delivery not found"},
               409: {"description": "Not allowed in the current state"}},
)

SAVE_FAILED = "Unable to save the delivery update."


@router.post("", response_model=Delivery, status_code=201)
def create_delivery(order_id: int, customer: Customer = Depends(get_current_user)):
    with storage_failure(SAVE_FAILED):
        return delivery_services.create_delivery(order_id, customer.customerId)


@router.get("", response_model=Delivery)
def retrieve_delivery(order_id: int, customer: Customer = Depends(get_current_user)):
    return delivery_services.retrieve_delivery(order_id, customer.customerId)


@router.patch("/driver", response_model=Delivery)
def assign_driver(order_id: int, assignment: DriverAssignment, customer: Customer = Depends(get_current_user)):
    with storage_failure(SAVE_FAILED):
        return delivery_services.assign_driver(order_id, customer.customerId, assignment.driver_id)


@router.patch("/status", response_model=Delivery)
def dispatch_delivery(order_id: int, progress: DeliveryProgress, customer: Customer = Depends(get_current_user)):
    # The request body only admits "out_for_delivery"
    with storage_failure(SAVE_FAILED):
        return delivery_services.dispatch_delivery(order_id, customer.customerId)


@router.post("/complete", response_model=Delivery)
def complete_delivery(order_id: int, customer: Customer = Depends(get_current_user)):
    with storage_failure(SAVE_FAILED):
        return delivery_services.complete_delivery(order_id, customer.customerId)

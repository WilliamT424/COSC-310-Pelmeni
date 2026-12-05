from collections.abc import Callable

from app.errors import ConflictError, NotFoundError
from app.repositories import order_repository
from app.schemas.delivery import DeliveryStatus
from app.schemas.order import OrderStatus
from app.services.order_services import OrderNotFound, require_order


class DeliveryNotFound(NotFoundError):
    pass


class InvalidDeliveryTransition(ConflictError):
    pass


def _require_delivery(order: dict) -> dict:
    delivery = order.get("delivery")
    if delivery is None:
        raise DeliveryNotFound("Delivery not found")
    return delivery


def _change_delivery(order_id: int, change: Callable[[dict], None]) -> dict:
    """Apply `change` to the order and its delivery, and return the delivery.

    Callers check that the user may access the order (see app/dependencies).
    """
    order = order_repository.modify_order(order_id, change)
    if order is None:
        raise OrderNotFound(f"Order {order_id} not found")
    return order["delivery"]


def list_delivery_queue(current_user: dict) -> list[dict]:
    """Orders that are ready or already have a delivery, limited to the user's restaurant for owners."""
    if current_user["role"] == "admin":
        orders = order_repository.read_orders_file()
    else:
        orders = order_repository.get_orders_by_restaurant(current_user["restaurant_id"])
    return [o for o in orders if o["status"] == OrderStatus.READY or o.get("delivery") is not None]


def create_delivery(order_id: int) -> dict:
    def create(order: dict):
        if order.get("delivery") is not None:
            raise InvalidDeliveryTransition("Order already has a delivery")
        if order["status"] != OrderStatus.READY:
            raise InvalidDeliveryTransition("Order must be ready before creating a delivery")
        order["delivery"] = {"order_id": order_id, "driver_id": None, "status": DeliveryStatus.PENDING}

    return _change_delivery(order_id, create)


def retrieve_delivery(order_id: int) -> dict:
    return _require_delivery(require_order(order_id))


def assign_driver(order_id: int, driver_id: int) -> dict:
    def assign(order: dict):
        delivery = _require_delivery(order)
        before_dispatch = (DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED)
        if order["status"] != OrderStatus.READY or delivery["status"] not in before_dispatch:
            raise InvalidDeliveryTransition("Driver can only be assigned before dispatch")
        delivery.update(driver_id=driver_id, status=DeliveryStatus.ASSIGNED)

    return _change_delivery(order_id, assign)


def dispatch_delivery(order_id: int) -> dict:
    def dispatch(order: dict):
        delivery = _require_delivery(order)
        if (order["status"] != OrderStatus.READY or delivery["status"] != DeliveryStatus.ASSIGNED
                or delivery["driver_id"] is None):
            raise InvalidDeliveryTransition("A ready order and assigned driver are required for dispatch")
        order["status"] = OrderStatus.OUT_FOR_DELIVERY
        delivery["status"] = DeliveryStatus.OUT_FOR_DELIVERY

    return _change_delivery(order_id, dispatch)


def complete_delivery(order_id: int) -> dict:
    def complete(order: dict):
        delivery = _require_delivery(order)
        if order["status"] == OrderStatus.DELIVERED and delivery["status"] == DeliveryStatus.DELIVERED:
            return  # repeating a completion is harmless
        if (order["status"] != OrderStatus.OUT_FOR_DELIVERY
                or delivery["status"] != DeliveryStatus.OUT_FOR_DELIVERY):
            raise InvalidDeliveryTransition("Delivery must be out for delivery before completion")
        order["status"] = OrderStatus.DELIVERED
        delivery["status"] = DeliveryStatus.DELIVERED

    return _change_delivery(order_id, complete)

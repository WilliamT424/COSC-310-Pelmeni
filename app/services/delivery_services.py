from app.repositories import delivery_repository


class DeliveryNotFound(Exception):
    pass


class InvalidDeliveryTransition(Exception):
    pass


def _get_delivery(order: dict) -> dict:
    delivery = order.get("delivery")
    if delivery is None:
        raise DeliveryNotFound("Delivery not found")
    return delivery


def _change_delivery(order_id: int, customer_id: int | None, change) -> dict:
    delivery = delivery_repository.change_delivery(order_id, customer_id, change)
    if delivery is None:
        raise DeliveryNotFound("Order not found")
    return delivery


def create_delivery(order_id: int, customer_id: int | None) -> dict:
    def create(order):
        if order.get("delivery") is not None:
            raise InvalidDeliveryTransition("Order already has a delivery")
        if order["status"] != "ready":
            raise InvalidDeliveryTransition("Order must be ready before creating a delivery")
        return {"order_id": order_id, "driver_id": None, "status": "pending"}

    return _change_delivery(order_id, customer_id, create)


def retrieve_delivery(order_id: int, customer_id: int | None) -> dict:
    delivery = delivery_repository.get_delivery(order_id, customer_id)
    if delivery is None:
        raise DeliveryNotFound("Delivery not found")
    return delivery


def assign_driver(order_id: int, customer_id: int | None, driver_id: int) -> dict:
    def assign(order):
        delivery = _get_delivery(order)
        if order["status"] != "ready" or delivery["status"] not in ("pending", "assigned"):
            raise InvalidDeliveryTransition("Driver can only be assigned before dispatch")
        return {**delivery, "driver_id": driver_id, "status": "assigned"}

    return _change_delivery(order_id, customer_id, assign)


def update_delivery_progress(order_id: int, customer_id: int | None, status: str) -> dict:
    if status != "out_for_delivery":
        raise InvalidDeliveryTransition("Unsupported delivery progress status")

    def dispatch(order):
        delivery = _get_delivery(order)
        if order["status"] != "ready" or delivery["status"] != "assigned" or delivery["driver_id"] is None:
            raise InvalidDeliveryTransition("A ready order and assigned driver are required for dispatch")
        order["status"] = status
        return {**delivery, "status": status}

    return _change_delivery(order_id, customer_id, dispatch)


def complete_delivery(order_id: int, customer_id: int | None) -> dict:
    def complete(order):
        delivery = _get_delivery(order)
        if order["status"] == delivery["status"] == "delivered":
            return delivery
        if order["status"] != "out_for_delivery" or delivery["status"] != "out_for_delivery":
            raise InvalidDeliveryTransition("Delivery must be out for delivery before completion")
        order["status"] = "delivered"
        return {**delivery, "status": "delivered"}

    return _change_delivery(order_id, customer_id, complete)

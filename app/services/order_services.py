from app.errors import ConflictError, NotFoundError
from app.repositories import order_repository
from app.schemas.order import OrderStatus

# Changes the order status endpoint may make
ORDER_STATUS_TRANSITIONS = {
    OrderStatus.PENDING: (OrderStatus.CONFIRMED, OrderStatus.CANCELLED),
    OrderStatus.CONFIRMED: (OrderStatus.PREPARING, OrderStatus.CANCELLED),
    OrderStatus.PREPARING: (OrderStatus.READY,),
}
# Changes only the delivery workflow may make (see delivery_services)
DELIVERY_STATUS_TRANSITIONS = {
    OrderStatus.READY: OrderStatus.OUT_FOR_DELIVERY,
    OrderStatus.OUT_FOR_DELIVERY: OrderStatus.DELIVERED,
}


class OrderNotFound(NotFoundError):
    pass


class InvalidOrderTransition(ConflictError):
    pass


def retrieve_order(order_id: int) -> dict | None:
    return order_repository.get_order(order_id)


def require_order(order_id: int) -> dict:
    order = retrieve_order(order_id)
    if order is None:
        raise OrderNotFound(f"Order {order_id} not found")
    return order


def retrieve_customer_orders(customer_id: int) -> list[dict]:
    return order_repository.get_orders_by_customer(customer_id)


def update_order_status(order_id: int, new_status: OrderStatus) -> dict:
    def transition(order: dict):
        current = order["status"]
        if DELIVERY_STATUS_TRANSITIONS.get(current) == new_status:
            raise InvalidOrderTransition("Use the delivery endpoints to update delivery status")
        if new_status not in ORDER_STATUS_TRANSITIONS.get(current, ()):
            raise InvalidOrderTransition(f"Cannot transition order from '{current}' to '{new_status}'")
        order["status"] = new_status

    order = order_repository.modify_order(order_id, transition)
    if order is None:
        raise OrderNotFound(f"Order {order_id} not found")
    return order

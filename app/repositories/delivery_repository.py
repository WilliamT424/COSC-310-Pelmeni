from collections.abc import Callable

from app.repositories import order_repository


def get_delivery(order_id: int, customer_id: int | None) -> dict | None:
    order = order_repository.get_order(order_id)
    if order is None or (customer_id is not None and order["customerId"] != customer_id):
        return None
    return order.get("delivery")


def change_delivery(
    order_id: int, customer_id: int | None, change: Callable[[dict], dict],
) -> dict | None:
    # Store delivery beside order status so both changes commit in one file replacement.
    with order_repository.order_file_lock:
        orders = order_repository.read_orders_file()
        for order in orders:
            if order["orderId"] == order_id and (customer_id is None or order["customerId"] == customer_id):
                delivery = change(order)
                order["delivery"] = delivery
                order_repository.write_orders_file(orders)
                return delivery
    return None

from collections.abc import Callable

from app.repositories.json_storage import DATA_DIR, JsonStore, next_id

ORDERS_FILE = DATA_DIR / "orders.json"
_store = JsonStore()


# File paths are resolved at call time so tests can point ORDERS_FILE at a temp copy
def read_orders_file(file_path=None) -> list[dict]:
    return _store.read(file_path or ORDERS_FILE)


def write_orders_file(data, file_path=None):
    _store.write(data, file_path or ORDERS_FILE)


def get_order(order_id: int, file_path=None) -> dict | None:
    return next((o for o in read_orders_file(file_path) if o["orderId"] == order_id), None)


def get_orders_by_customer(customer_id: int, file_path=None) -> list[dict]:
    return [o for o in read_orders_file(file_path) if o["customerId"] == customer_id]


def get_orders_by_restaurant(restaurant_id: int, file_path=None) -> list[dict]:
    return [o for o in read_orders_file(file_path) if o["restaurant_id"] == restaurant_id]


def add_order(build: Callable[[int], dict]) -> dict:
    """Save the order returned by `build(order_id)` under the next free id."""
    with _store.lock:
        orders = read_orders_file()
        order = build(next_id(orders, "orderId"))
        orders.append(order)
        write_orders_file(orders)
        return order


def modify_order(order_id: int, change: Callable[[dict], None]) -> dict | None:
    """Apply `change` to a stored order and save. Nothing is saved if it raises.

    Delivery details live inside the order record, so an order and its delivery are always
    written together in one file replacement.
    """
    with _store.lock:
        orders = read_orders_file()
        for order in orders:
            if order["orderId"] == order_id:
                change(order)
                write_orders_file(orders)
                return order
    return None

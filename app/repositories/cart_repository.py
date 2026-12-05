from collections.abc import Callable

from app.repositories.json_storage import DATA_DIR, JsonStore, next_id

CARTS_FILE = DATA_DIR / "carts.json"
_store = JsonStore()

# Held by checkout so a cart can't change between being read and being cleared
cart_lock = _store.lock


# File paths are resolved at call time so tests can point CARTS_FILE at a temp copy
def read_carts_file(file_path=None) -> list[dict]:
    return _store.read(file_path or CARTS_FILE)


def write_carts_file(data, file_path=None):
    _store.write(data, file_path or CARTS_FILE)


def _find(carts: list[dict], customer_id: int, restaurant_id: int) -> dict | None:
    for cart in carts:
        if cart["customer_id"] == customer_id and cart["restaurant_id"] == restaurant_id:
            return cart
    return None


def _new_cart(carts: list[dict], customer_id: int, restaurant_id: int) -> dict:
    cart = {"id": next_id(carts), "customer_id": customer_id, "restaurant_id": restaurant_id, "items": []}
    carts.append(cart)
    return cart


def get_cart(customer_id: int, restaurant_id: int) -> dict | None:
    return _find(read_carts_file(), customer_id, restaurant_id)


def get_or_create_cart(customer_id: int, restaurant_id: int) -> dict:
    with _store.lock:
        carts = read_carts_file()
        cart = _find(carts, customer_id, restaurant_id)
        if cart is None:
            cart = _new_cart(carts, customer_id, restaurant_id)
            write_carts_file(carts)
        return cart


def modify_cart(
    customer_id: int, restaurant_id: int, change: Callable[[dict], None], create: bool = False,
) -> dict | None:
    """Apply `change` to a cart and save. Nothing is saved if it raises.

    A missing cart is created when `create` is true; otherwise None is returned.
    """
    with _store.lock:
        carts = read_carts_file()
        cart = _find(carts, customer_id, restaurant_id)
        if cart is None:
            if not create:
                return None
            cart = _new_cart(carts, customer_id, restaurant_id)
        change(cart)
        write_carts_file(carts)
        return cart

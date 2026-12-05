from app.errors import ConflictError, NotFoundError
from app.repositories import cart_repository
from app.schemas.cart import MAX_ITEM_QUANTITY
from app.services.customer_services import CustomerNotFound, retrieve_customer
from app.services.menu_services import MenuItemNotFound, get_menu_item
from app.services.pricing import calculate_totals
from app.services.restaurant_services import require_restaurant


class CartNotFound(NotFoundError):
    pass


class CartItemNotFound(NotFoundError):
    pass


class InvalidQuantity(ConflictError):
    pass


def check_quantity(item_id: int, quantity) -> None:
    """The quantity rule shared by the cart and checkout. Raises InvalidQuantity."""
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
        raise InvalidQuantity(f"Invalid quantity for menu item {item_id}")
    if quantity > MAX_ITEM_QUANTITY:
        raise InvalidQuantity(f"Quantity for menu item {item_id} exceeds the maximum of {MAX_ITEM_QUANTITY}")


def _require_active_customer(customer_id: int) -> None:
    customer = retrieve_customer(customer_id)
    if customer is None or not customer.status:
        raise CustomerNotFound("Customer not found or inactive")


def _find_line(cart: dict, menu_id: int, item_id: int) -> dict | None:
    for line in cart["items"]:
        if line["menu_item_id"] == item_id and line["menu_id"] == menu_id:
            return line
    return None


def _require_line(cart: dict, menu_id: int, item_id: int) -> dict:
    line = _find_line(cart, menu_id, item_id)
    if line is None:
        raise CartItemNotFound("Cart item not found")
    return line


def _modify_existing_cart(customer_id: int, restaurant_id: int, change) -> dict:
    _require_active_customer(customer_id)
    cart = cart_repository.modify_cart(customer_id, restaurant_id, change)
    if cart is None:
        raise CartNotFound("Cart not found")
    return _with_totals(cart)


def get_or_create_cart(customer_id: int, restaurant_id: int) -> dict:
    """The customer's cart for a restaurant. An empty one is saved if there is none yet."""
    _require_active_customer(customer_id)
    require_restaurant(restaurant_id)
    return _with_totals(cart_repository.get_or_create_cart(customer_id, restaurant_id))


def add_item_to_cart(customer_id: int, restaurant_id: int, menu_id: int, item_id: int, quantity: int) -> dict:
    _require_active_customer(customer_id)

    item = get_menu_item(restaurant_id, menu_id, item_id)
    if item is None:
        raise MenuItemNotFound("Menu item not found")
    if not item["available"]:
        raise MenuItemNotFound(f"Menu item '{item['name']}' is not available")

    def add(cart: dict):
        line = _find_line(cart, menu_id, item_id)
        new_quantity = quantity if line is None else line["quantity"] + quantity
        check_quantity(item_id, new_quantity)
        if line is None:
            cart["items"].append({
                "menu_item_id": item_id,
                "menu_id": menu_id,
                "name": item["name"],
                "price": item["price"],
                "quantity": new_quantity,
            })
        else:
            line["quantity"] = new_quantity

    return _with_totals(cart_repository.modify_cart(customer_id, restaurant_id, add, create=True))


def update_cart_item(customer_id: int, restaurant_id: int, menu_id: int, item_id: int, quantity: int) -> dict:
    check_quantity(item_id, quantity)

    def update(cart: dict):
        _require_line(cart, menu_id, item_id)["quantity"] = quantity

    return _modify_existing_cart(customer_id, restaurant_id, update)


def remove_cart_item(customer_id: int, restaurant_id: int, menu_id: int, item_id: int) -> dict:
    def remove(cart: dict):
        cart["items"].remove(_require_line(cart, menu_id, item_id))

    return _modify_existing_cart(customer_id, restaurant_id, remove)


def clear_cart(customer_id: int, restaurant_id: int) -> dict:
    return _modify_existing_cart(customer_id, restaurant_id, lambda cart: cart.update(items=[]))


def _with_current_menu_data(restaurant_id: int, line: dict) -> dict:
    """A cart line with the menu's current name and price. A line whose item is gone is left as stored."""
    item = get_menu_item(restaurant_id, line["menu_id"], line["menu_item_id"])
    if item is None:
        return line
    return {**line, "name": item["name"], "price": item["price"]}


def _with_totals(cart: dict) -> dict:
    """The cart as returned to clients: current menu prices and the backend-calculated totals."""
    items = [_with_current_menu_data(cart["restaurant_id"], line) for line in cart["items"]]
    return {**cart, "items": items, **calculate_totals(items)}

import logging
import threading
from datetime import datetime, timezone

from app.repositories.cart_repository import get_cart
from app.repositories.order_repository import order_file_lock, read_orders_file, write_orders_file
from app.schemas.order import Order
from app.services.cart_services import calculate_cart_totals, clear_cart
from app.services.user_services import get_user
from app.services.menu_services import list_menu_items
from app.services.restaurant_services import get_restaurant

ORDER_STATUS_PENDING = "pending"
MAX_ITEM_QUANTITY = 99  # business rule: most units of a single menu item per order

logger = logging.getLogger(__name__)

# Checkout is read-modify-write on JSON files; serialize it so two requests can't
# share an order id or both check out the same cart.
_checkout_lock = threading.Lock()


class CheckoutError(Exception):
    """Base class: checkout could not proceed and nothing was saved."""


class CustomerNotFound(CheckoutError):
    """The customer doesn't exist or is inactive."""


class CartNotFound(CheckoutError):
    pass


class InvalidCart(CheckoutError):
    """The cart breaks a business rule (empty, bad quantity, missing restaurant or item, unavailable item)."""


def _reprice_items(cart: dict) -> list[dict]:
    """Validate every cart line against current menu data and rebuild it with the current name and price.

    Prices stored in the cart are never trusted.
    """
    if not cart["items"]:
        raise InvalidCart("Cart is empty")

    items = []
    for line in cart["items"]:
        quantity = line["quantity"]
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
            raise InvalidCart(f"Invalid quantity for menu item {line['menu_item_id']}")
        if quantity > MAX_ITEM_QUANTITY:
            raise InvalidCart(f"Quantity for menu item {line['menu_item_id']} exceeds the maximum of {MAX_ITEM_QUANTITY}")
        menu_items = list_menu_items(cart["restaurant_id"], line["menu_id"])
        item = next((i for i in menu_items or [] if i["id"] == line["menu_item_id"]), None)
        if item is None:
            raise InvalidCart(f"Menu item {line['menu_item_id']} not found on this restaurant's menu")
        if not item["available"]:
            raise InvalidCart(f"Menu item '{item['name']}' is not available")
        items.append({
            "menu_item_id": item["id"],
            "menu_id": line["menu_id"],
            "name": item["name"],
            "price": item["price"],
            "quantity": quantity,
        })
    return items


def checkout(customer_id: int, restaurant_id: int) -> dict:
    with _checkout_lock:
        return _checkout(customer_id, restaurant_id)


def _checkout(customer_id: int, restaurant_id: int) -> dict:
    """Turn the customer's cart for a restaurant into a saved order.

    Order of operations matters: validate, reprice, save the order, and only then clear the cart.
    If anything fails before the order is saved the cart is left untouched.
    Raises a CheckoutError subclass when the checkout is refused.
    """
    customer = get_user(customer_id)
    if customer is None or customer.role != "customer" or not customer.status:
        raise CustomerNotFound(f"Customer {customer_id} not found or inactive")

    cart = get_cart(customer_id, restaurant_id)
    if cart is None:
        raise CartNotFound(f"Customer {customer_id} has no cart for restaurant {restaurant_id}")

    restaurant = get_restaurant(restaurant_id)
    if restaurant is None:
        raise InvalidCart(f"Restaurant {restaurant_id} no longer exists")

    items = _reprice_items(cart)
    totals = calculate_cart_totals({"items": items})  # same calculation the cart uses, on current prices

    with order_file_lock:
        orders = read_orders_file()
        order = Order(
            orderId=max((o["orderId"] for o in orders), default=0) + 1,
            customerId=customer.userId,
            restaurant_id=restaurant["id"],
            restaurant_name=restaurant["name"],
            deliveryAddress=customer.deliveryAddress,
            items=items,
            subtotal=totals["subtotal"],
            total=totals["total"],
            status=ORDER_STATUS_PENDING,
            created_at=datetime.now(timezone.utc).isoformat(),
        ).model_dump()
        orders.append(order)
        write_orders_file(orders)

    # Only after the order is safely persisted. The order is already saved, so a failure here must not
    # report checkout as failed (the customer would retry and be charged twice); log it and return the order.
    try:
        clear_cart(customer_id, restaurant_id)
    except Exception:
        logger.exception("Order %s saved but cart for customer %s / restaurant %s could not be cleared",
                         order["orderId"], customer_id, restaurant_id)
    return order

import logging
from datetime import datetime, timezone

from app.errors import ConflictError
from app.repositories import cart_repository, order_repository
from app.schemas.customer import Customer
from app.schemas.order import Order, OrderStatus
from app.services import cart_services, customer_services
from app.services.menu_services import get_menu_item
from app.services.pricing import calculate_totals
from app.services.restaurant_services import get_restaurant

logger = logging.getLogger(__name__)


class CheckoutError(Exception):
    """Base class: checkout could not proceed and nothing was saved."""


class CustomerNotFound(CheckoutError, customer_services.CustomerNotFound):
    """The customer doesn't exist or is inactive."""


class CartNotFound(CheckoutError, cart_services.CartNotFound):
    pass


class InvalidCart(CheckoutError, ConflictError):
    """The cart breaks a business rule (empty, bad quantity, missing restaurant or item, unavailable item)."""


def _reprice_line(restaurant_id: int, line: dict) -> dict:
    """Validate a cart line against current menu data. Prices stored in the cart are never trusted."""
    item_id, quantity = line["menu_item_id"], line["quantity"]
    try:
        cart_services.check_quantity(item_id, quantity)
    except cart_services.InvalidQuantity as error:
        raise InvalidCart(str(error)) from error

    item = get_menu_item(restaurant_id, line["menu_id"], item_id)
    if item is None:
        raise InvalidCart(f"Menu item {item_id} not found on this restaurant's menu")
    if not item["available"]:
        raise InvalidCart(f"Menu item '{item['name']}' is not available")

    return {
        "menu_item_id": item["id"],
        "menu_id": line["menu_id"],
        "name": item["name"],
        "price": item["price"],
        "quantity": quantity,
    }


def _build_order(customer: Customer, restaurant: dict, items: list[dict]):
    def build(order_id: int) -> dict:
        return Order(
            orderId=order_id,
            customerId=customer.customerId,
            restaurant_id=restaurant["id"],
            restaurant_name=restaurant["name"],
            deliveryAddress=customer.deliveryAddress,
            items=items,
            **calculate_totals(items),
            status=OrderStatus.PENDING,
            created_at=datetime.now(timezone.utc).isoformat(),
        ).model_dump(mode="json")

    return build


def _validate(customer_id: int, restaurant_id: int):
    """Everything an order is built from. Raises a CheckoutError subclass when checkout is refused."""
    customer = customer_services.retrieve_customer(customer_id)
    if customer is None or not customer.status:
        raise CustomerNotFound(f"Customer {customer_id} not found or inactive")

    cart = cart_repository.get_cart(customer_id, restaurant_id)
    if cart is None:
        raise CartNotFound(f"Customer {customer_id} has no cart for restaurant {restaurant_id}")

    restaurant = get_restaurant(restaurant_id)
    if restaurant is None:
        raise InvalidCart(f"Restaurant {restaurant_id} no longer exists")

    if not cart["items"]:
        raise InvalidCart("Cart is empty")
    items = [_reprice_line(restaurant_id, line) for line in cart["items"]]

    return customer, restaurant, items


def _clear_ordered_cart(order: dict) -> None:
    # The order is already saved, so a failure here must not report checkout as failed
    # (the customer would retry and be charged twice); log it instead.
    try:
        cart_services.clear_cart(order["customerId"], order["restaurant_id"])
    except Exception:
        logger.exception("Order %s saved but cart for customer %s / restaurant %s could not be cleared",
                         order["orderId"], order["customerId"], order["restaurant_id"])


def checkout(customer_id: int, restaurant_id: int) -> dict:
    """Turn the customer's cart for a restaurant into a saved order.

    Order of operations matters: validate and reprice, save the order, and only then clear the cart.
    If anything fails before the order is saved the cart is left untouched. The cart lock is held
    throughout, so a cart can't be checked out twice or changed part way through.
    """
    with cart_repository.cart_lock:
        order = order_repository.add_order(_build_order(*_validate(customer_id, restaurant_id)))
        _clear_ordered_cart(order)
        return order

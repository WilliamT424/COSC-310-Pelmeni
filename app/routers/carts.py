from fastapi import APIRouter, Depends

from app.dependencies.dependencies import require_customer_ownership
from app.error_handlers import storage_failure
from app.schemas.cart import Cart, CartItemCreate, CartItemUpdate
from app.schemas.order import Order
from app.services import cart_services, checkout_services

router = APIRouter(
    prefix="/customers/{customer_id}",
    tags=["Cart and checkout"],
    dependencies=[Depends(require_customer_ownership)],
)

CART_ERRORS = {404: {"description": "Customer not found or inactive, or restaurant not found"}}


@router.post(
    "/cart",
    response_model=Cart,
    status_code=201,
    summary="Create or retrieve a customer's cart",
    description="Creates an empty cart for the customer and restaurant, or returns the existing cart.",
    responses=CART_ERRORS,
)
def create_cart(customer_id: int, restaurant_id: int):
    return cart_services.get_or_create_cart(customer_id, restaurant_id)


@router.get(
    "/cart",
    response_model=Cart,
    summary="Retrieve a customer's cart",
    description="Returns the customer's cart for the restaurant, including calculated totals. "
                "An empty cart is created if there is none.",
    responses=CART_ERRORS,
)
def get_cart(customer_id: int, restaurant_id: int):
    return cart_services.get_or_create_cart(customer_id, restaurant_id)


@router.post(
    "/cart/items",
    response_model=Cart,
    summary="Add an item to a customer's cart",
    description="Adds an available menu item to the customer's cart. The item price is taken from the menu.",
    responses={404: {"description": "Menu item not found or unavailable"},
               409: {"description": "The cart would exceed the maximum quantity of the item"},
               422: {"description": "Invalid quantity or item data"}},
)
def add_item(customer_id: int, item: CartItemCreate):
    return cart_services.add_item_to_cart(
        customer_id, item.restaurant_id, item.menu_id, item.menu_item_id, item.quantity
    )


@router.patch(
    "/cart/items/{menu_item_id}",
    response_model=Cart,
    summary="Update cart item quantity",
    description="Updates the quantity of an item in the customer's cart.",
    responses={404: {"description": "Cart or item not found"}, 422: {"description": "Invalid quantity"}},
)
def update_item(customer_id: int, menu_item_id: int, restaurant_id: int, menu_id: int, updates: CartItemUpdate):
    return cart_services.update_cart_item(customer_id, restaurant_id, menu_id, menu_item_id, updates.quantity)


@router.delete(
    "/cart/items/{menu_item_id}",
    response_model=Cart,
    summary="Remove an item from a customer's cart",
    description="Removes the specified menu item from the customer's cart.",
    responses={404: {"description": "Cart or item not found"}},
)
def remove_item(customer_id: int, menu_item_id: int, restaurant_id: int, menu_id: int):
    return cart_services.remove_cart_item(customer_id, restaurant_id, menu_id, menu_item_id)


@router.delete(
    "/cart",
    response_model=Cart,
    summary="Clear a customer's cart",
    description="Removes all items from the customer's cart while keeping the cart.",
    responses={404: {"description": "Cart not found or customer inactive"}},
)
def clear_cart(customer_id: int, restaurant_id: int):
    return cart_services.clear_cart(customer_id, restaurant_id)


@router.post(
    "/checkout",
    status_code=201,
    response_model=Order,
    summary="Check out a customer's cart",
    description="Validates the customer's cart for the restaurant against current restaurant and menu data, "
                "recalculates prices and the total, saves an order, and only then clears the cart. "
                "Nothing is saved if validation fails.",
    responses={404: {"description": "Customer not found or inactive, or the customer has no cart for this restaurant"},
               409: {"description": "Cart cannot be checked out (empty, invalid quantity, restaurant or item missing, "
                                    "item unavailable)"}},
)
def checkout(customer_id: int, restaurant_id: int):
    with storage_failure("Unable to save the order. Your cart has not been cleared."):
        return checkout_services.checkout(customer_id, restaurant_id)

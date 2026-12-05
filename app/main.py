from typing import Annotated, Optional
from pathlib import Path
import logging
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, status, HTTPException, Query, Path as APIPath
from app.services.order_services import retrieve_order, retrieve_customer_orders, update_order_status, OrderNotFound, InvalidOrderTransition
from app.services.restaurant_services import create_restaurant_service, list_restaurants, get_restaurant, search_restaurants, update_restaurant_service
from app.services.menu_services import list_menus_for_restaurant, list_menu_items, get_menu_item, add_menu_item, update_menu_item
from app.services.checkout_services import checkout, CheckoutError, CustomerNotFound, CartNotFound
from app.schemas.menu import menuItem, MenuItemCreate, MenuItemUpdate
from app.schemas.restaurant import Restaurant, RestaurantCreate, RestaurantUpdate
from app.schemas.user import User, UserCreate, UserUpdate
from app.services.user_services import deactivate_user, get_user, register_new_user, update_user
from app.services.auth_services import authenticate_user, create_access_token
from app.dependencies.dependencies import get_current_user, require_customer_ownership, require_user_access, require_role
from app.schemas.auth import LoginRequest, Token
from app.schemas.cart import Cart, CartItemCreate, CartItemUpdate
from app.schemas.order import Order, OrdersResponse, OrderStatus
from app.services.cart_services import create_cart, get_customer_cart, add_item_to_cart, update_cart_item, remove_cart_item, clear_cart, RestaurantNotFound
from fastapi import Depends
from app.schemas.delivery import Delivery, DeliveryOrderSummary, DeliveryProgress, DriverAssignment
from app.services import delivery_services
from app.repositories import order_repository
from app.services.reporting_services import get_most_ordered_items, get_order_counts_by_status, get_revenue_by_restaurant
from app.schemas.reporting import MostOrderedItemsReport, OrderStatusReport, RevenueReport
logger = logging.getLogger(__name__)
app = FastAPI()

@app.get("/")
async def root():
    return {"message": "Welcome to Pelmeni!"}

@app.get("/health")
async def health(status_code: int = status.HTTP_200_OK):
    return {"status": "healthy"}

@app.get("/restaurants")
async def get_restaurants():
    data = list_restaurants()
    return {"restaurants": data}

@app.get(
    "/users/{user_id}",
    response_model=User,
    summary="Get a user",
    description="Returns a user profile, role, delivery address, and account status.",
    responses={404: {"description": "User not found"}},
)
async def get_user_route(
    user_id: Annotated[int, APIPath(description="Server-assigned user ID.")],
    current_user=Depends(require_user_access),
):
    user = get_user(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.post(
    "/users",
    status_code=201,
    response_model=User,
    summary="Create a user",
    description="Creates a user with the customer role by default. The user ID is assigned by the server.",
    responses={409: {"description": "An account with this email already exists"}, 422: {"description": "Invalid or incomplete user data"}},
)
async def create_user_route(new_user: UserCreate):
    user = register_new_user(new_user)
    if isinstance(user, str):
        raise HTTPException(status_code=409, detail=user)
    return user


@app.patch(
    "/users/{user_id}",
    response_model=User,
    summary="Update a user",
    description="Updates provided user profile and delivery-address fields. The user's role cannot be changed through this route.",
    responses={404: {"description": "User not found"}, 422: {"description": "Invalid user data"}},
)
async def update_user_route(
    user_id: Annotated[int, APIPath(description="ID of the user to update.")],
    updates: UserUpdate,
    current_user=Depends(require_user_access),
):
    try:
        user = update_user(user_id, updates.model_dump(exclude_unset=True))
    except ValueError as error:
        status_code = 409 if str(error) == "Email is already in use" else 422
        raise HTTPException(status_code=status_code, detail=str(error)) from error
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.post(
    "/users/{user_id}/deactivate",
    response_model=User,
    summary="Deactivate a user",
    description="Marks a user account inactive without deleting its record.",
    responses={404: {"description": "User not found"}},
)
async def deactivate_user_route(
    user_id: Annotated[int, APIPath(description="ID of the user to deactivate.")],
    current_user=Depends(require_user_access),
):
    user = deactivate_user(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.get(
    "/restaurants/search",
    summary="Search and filter restaurants",
    description="Returns restaurants matching all provided filters. With no filters, returns every restaurant. "
                "An empty result is returned as an empty list with status 200.",
    responses={422: {"description": "Invalid filter value (e.g. non-numeric or negative)"}},
)
async def search_restaurants_route(
    name: Optional[str] = Query(None, description="Case-insensitive substring of the restaurant name"),
    cuisine: Optional[str] = Query(None, description="Case-insensitive substring of the cuisine"),
    min_rating: Optional[float] = Query(None, ge=0, le=5, description="Minimum rating (0-5)"),
    max_delivery_time: Optional[int] = Query(None, ge=0, description="Maximum delivery time in minutes"),
):
    return {"restaurants": search_restaurants(name, cuisine, min_rating, max_delivery_time)}

@app.get("/restaurants/{restaurant_id}") #get request to retrieve the details of a specific restaurant; 
async def restaurant_details(restaurant_id: int):
    restaurant = get_restaurant(restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found by id")
    return restaurant

@app.get("/restaurants/{restaurant_id}/menus")  #get request to view menus
async def get_restaurant_menus(restaurant_id: int):
    if get_restaurant(restaurant_id) is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return list_menus_for_restaurant(restaurant_id)

@app.get(
    "/restaurants/{restaurant_id}/menus/{menu_id}/items",
    response_model=list[menuItem],
    summary="List menu items",
    description="Returns every item on the given menu of the given restaurant.",
    responses={404: {"description": "Menu not found for this restaurant"}},
)
async def get_menu_items(restaurant_id: int, menu_id: int):
    items = list_menu_items(restaurant_id, menu_id)
    if items is None:
        raise HTTPException(status_code=404, detail="Menu not found")
    return items

@app.get(
    "/restaurants/{restaurant_id}/menus/{menu_id}/items/{item_id}",
    response_model=menuItem,
    summary="Get a menu item",
    description="Returns a single item from the given menu of the given restaurant.",
    responses={404: {"description": "Menu or menu item not found"}},
)
async def get_single_menu_item(restaurant_id: int, menu_id: int, item_id: int):
    item = get_menu_item(restaurant_id, menu_id, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Menu item not found")
    return item

@app.post(
    "/customers/{customer_id}/cart",
    response_model=Cart,
    status_code=201,
    summary="Create or retrieve a customer's cart",
    description="Creates an empty cart for the customer and restaurant, or returns the existing cart.",
    responses={404: {"description": "Customer not found or inactive, or restaurant not found"},
               422: {"description": "Missing or invalid restaurant_id"}},
)
async def create_customer_cart(
    customer_id: int,
    restaurant_id: int,
    customer=Depends(require_customer_ownership)
):
    try:
        cart = create_cart(customer_id, restaurant_id)
    except RestaurantNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    if cart is None:
        raise HTTPException(status_code=404, detail="Customer not found or inactive")
    return cart

@app.get(
    "/customers/{customer_id}/cart",
    response_model=Cart,
    summary="Retrieve a customer's cart",
    description="Returns the customer's cart for the specified restaurant, including calculated totals.",
    responses={404: {"description": "Customer not found or inactive, or restaurant not found"}},
)
async def get_customer_cart_route(
    customer_id: int,
    restaurant_id: int,
    customer=Depends(require_customer_ownership)
):
    try:
        cart = get_customer_cart(customer_id, restaurant_id)
    except RestaurantNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    if cart is None:
        raise HTTPException(status_code=404, detail="Customer not found or inactive")
    return cart

@app.post(
    "/customers/{customer_id}/cart/items",
    response_model=Cart,
    summary="Add an item to a customer's cart",
    description="Adds an available menu item to the customer's cart. The item price is taken from the menu.",
    responses={404: {"description": "Customer or available menu item not found"}, 422: {"description": "Invalid quantity or item data"}},
)
async def add_item_to_customer_cart(
    customer_id: int,
    item: CartItemCreate,
    customer=Depends(require_customer_ownership)
):
    cart = add_item_to_cart(
        customer_id,
        item.restaurant_id,
        item.menu_id,
        item.menu_item_id,
        item.quantity
    )
    if cart is None:
        raise HTTPException(status_code=404, detail="Customer or available menu item not found")
    return cart

@app.patch(
    "/customers/{customer_id}/cart/items/{menu_item_id}",
    response_model=Cart,
    summary="Update cart item quantity",
    description="Updates the quantity of an item in the customer's cart.",
    responses={404: {"description": "Cart or item not found"}, 422: {"description": "Invalid quantity"}},
)
async def update_customer_cart_item(
    customer_id: int,
    menu_item_id: int,
    restaurant_id: int,
    menu_id: int,
    updates: CartItemUpdate,
    customer=Depends(require_customer_ownership)
):
    cart = update_cart_item(customer_id, restaurant_id, menu_id, menu_item_id, updates.quantity)
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart or item not found")
    return cart

@app.delete(
    "/customers/{customer_id}/cart/items/{menu_item_id}",
    response_model=Cart,
    summary="Remove an item from a customer's cart",
    description="Removes the specified menu item from the customer's cart.",
    responses={404: {"description": "Cart or item not found"}},
)
async def remove_customer_cart_item(
    customer_id: int,
    menu_item_id: int,
    restaurant_id: int,
    menu_id: int,
    customer=Depends(require_customer_ownership)
):
    cart = remove_cart_item(customer_id, restaurant_id, menu_id, menu_item_id)
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart or item not found")
    return cart

@app.delete(
    "/customers/{customer_id}/cart",
    response_model=Cart,
    summary="Clear a customer's cart",
    description="Removes all items from the customer's cart while keeping the cart.",
    responses={404: {"description": "Cart not found or customer inactive"}},
)
async def clear_customer_cart(
    customer_id: int,
    restaurant_id: int,
    customer=Depends(require_customer_ownership)
):
    cart = clear_cart(customer_id, restaurant_id)
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart not found or customer inactive")
    return cart



@app.post(
    "/restaurants",
    status_code=201,
    response_model=Restaurant,
    summary="Create a restaurant",
    description="Creates a restaurant and persists it. The id is assigned by the server.",
    responses={422: {"description": "Invalid restaurant data (missing field, rating outside 0-5, negative delivery time, empty name or cuisine)"}},
)
async def create_restaurant(new_restaurant: RestaurantCreate):
    return create_restaurant_service(new_restaurant)

@app.patch(
    "/restaurants/{restaurant_id}",
    response_model=Restaurant,
    summary="Update a restaurant",
    description="Updates only the provided fields of an existing restaurant. The id cannot be changed and provided fields cannot be null.",
    responses={404: {"description": "Restaurant not found"}, 422: {"description": "Invalid restaurant data"}},
)
def update_restaurant_route( restaurant_id: int, updates: RestaurantUpdate):
    restaurant = update_restaurant_service(restaurant_id, updates.model_dump(exclude_unset=True))
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant

@app.post(
    "/restaurants/{restaurant_id}/menus/{menu_id}/items",
    status_code=201,
    response_model=menuItem,
    summary="Add a menu item",
    description="Adds a new item to the given menu. The item id is assigned by the server.",
    responses={404: {"description": "Menu not found for this restaurant"}, 422: {"description": "Invalid item data"}},
)
async def add_item_to_menu(restaurant_id: int, menu_id: int, new_item: MenuItemCreate):
    item = add_menu_item(restaurant_id, menu_id, new_item)
    if item is None:
        raise HTTPException(status_code=404, detail="Menu not found")
    return item

@app.patch(
    "/restaurants/{restaurant_id}/menus/{menu_id}/items/{item_id}",
    response_model=menuItem,
    summary="Update a menu item",
    description="Updates only the provided fields of an existing menu item.",
    responses={404: {"description": "Menu or menu item not found"}, 422: {"description": "Invalid item data"}},
)
async def update_item_in_menu(restaurant_id: int, menu_id: int, item_id: int, updates: MenuItemUpdate):
    item = update_menu_item(restaurant_id, menu_id, item_id, updates)
    if item is None:
        raise HTTPException(status_code=404, detail="Menu item not found")
    return item

@app.post(
    "/customers/{customer_id}/checkout",
    status_code=201,
    response_model=Order,
    summary="Check out a customer's cart",
    description="Validates the customer's cart for the restaurant against current restaurant and menu data, recalculates prices "
                "and the total, saves an order, and only then clears the cart. Nothing is saved if validation fails.",
    responses={404: {"description": "Customer not found or inactive, or the customer has no cart for this restaurant"},
               409: {"description": "Cart cannot be checked out (empty, invalid quantity, restaurant or item missing, item unavailable)"},
               500: {"description": "Persistence or file access failure"}},
)

async def checkout_route(customer_id: int, restaurant_id: int, customer=Depends(require_customer_ownership)):
    try:
        return checkout(customer_id, restaurant_id)
    except (CustomerNotFound, CartNotFound) as error:
        raise HTTPException(status_code=404, detail=str(error))
    except CheckoutError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except OSError as error:
        logger.exception("Checkout failed for customer %s / restaurant %s", customer_id, restaurant_id)
        raise HTTPException(status_code=500, detail="Unable to complete checkout. Your cart has not been cleared.") from error

@app.post("/auth/login", response_model=Token)
def login(credentials: LoginRequest):

    user = authenticate_user(
        credentials.email,
        credentials.password
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    token = create_access_token(user["userId"])
    return {
        "access_token": token,
        "token_type": "bearer"
    }

@app.get("/auth/me")
def get_my_account(user=Depends(get_current_user)):
    account = {
        "userId": user["userId"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
    }
    if user["role"] == "restaurant-owner":
        account["restaurant_id"] = user["restaurant_id"]
    return account

@app.get(
    "/orders/{order_id}",
    response_model=Order,
    summary="Retrieve an order",
    description="Returns a single order by its ID. Only the customer who placed the order can retrieve it.",
    responses={401: {"description": "Not authenticated"},
               403: {"description": "The order belongs to another customer"},
               404: {"description": "Order not found"}},
)
async def get_order_route(order_id: int, customer=Depends(get_current_user)):
    order = retrieve_order(order_id)

    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if customer["role"] == "customer" and order["customerId"] != customer["customerId"]:
        raise HTTPException(status_code=403, detail="You cannot access another customer's order")
    if customer["role"] == "restaurant-owner" and order["restaurant_id"] != customer["restaurant_id"]:
        raise HTTPException(status_code=403, detail="You cannot access another restaurant's order")

    return order


@app.get(
    "/customers/{customer_id}/orders",
    response_model=OrdersResponse,
    summary="Retrieve a customer's orders",
    description="Returns all orders associated with a customer.",
)
async def get_customer_orders_route(customer_id: int, customer=Depends(require_customer_ownership)):
    orders = retrieve_customer_orders(customer_id)

    return {"orders": orders}


@app.patch("/orders/{order_id}/status", response_model=Order, summary="Update order status", responses={401: {"description": "Not authenticated"}, 403: {"description": "Insufficient permissions"}, 404: {"description": "Order not found"}, 409: {"description": "Invalid order transition"}, 500: {"description": "Persistence failure"}})
async def update_order_status_route(order_id: int, new_status: OrderStatus, current_user=Depends(get_current_user)):
    try:
        order = retrieve_order(order_id)
        if order is None:
            raise OrderNotFound(f"Order {order_id} not found")

        if current_user["role"] == "customer":
            if order["customerId"] != current_user["customerId"]:
                raise HTTPException(status_code=403, detail="You cannot update another customer's order")
            if new_status != "cancelled":
                raise HTTPException(status_code=403, detail="Customers may only cancel their own orders")
        elif current_user["role"] == "restaurant-owner":
            if order["restaurant_id"] != current_user["restaurant_id"]:
                raise HTTPException(status_code=403, detail="You cannot update another restaurant's order")
        elif current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        return update_order_status(order_id, new_status.value)
    except OrderNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except InvalidOrderTransition as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except OSError as error:
        logger.exception("Failed to persist order %s status update", order_id)
        raise HTTPException(status_code=500, detail="Unable to save the order update.") from error

def _run_delivery_operation(operation, order_id: int, current_user: dict, *args):
    try:
        if current_user["role"] == "restaurant-owner":
            order = retrieve_order(order_id)
            if order is not None and order["restaurant_id"] != current_user["restaurant_id"]:
                raise HTTPException(status_code=403, detail="You cannot access another restaurant's delivery")
        customer_id = current_user["customerId"] if current_user["role"] == "customer" else None
        return operation(order_id, customer_id, *args)
    except delivery_services.DeliveryNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except delivery_services.InvalidDeliveryTransition as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except OSError as error:
        logger.exception("Delivery operation failed for order %s", order_id)
        raise HTTPException(status_code=500, detail="Unable to access delivery data.") from error


@app.get("/deliveries", response_model=list[DeliveryOrderSummary], tags=["Delivery"])
def list_delivery_orders(
    order_id: int | None = None,
    current_user=Depends(require_role("restaurant-owner", "admin"))
):
    if order_id is not None:
        order = order_repository.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")

        if (
            current_user["role"] == "restaurant-owner"
            and order["restaurant_id"] != current_user["restaurant_id"]
        ):
            raise HTTPException(status_code=403, detail="You cannot access another restaurant's delivery")

        return [order]

    orders = order_repository.read_orders_file()

    if current_user["role"] == "restaurant-owner":
        orders = [
            order for order in orders
            if order["restaurant_id"] == current_user["restaurant_id"]
        ]

    return [
        order for order in orders
        if order["status"] == "ready" or order.get("delivery") is not None
    ]


@app.post("/orders/{order_id}/delivery", response_model=Delivery, status_code=201, tags=["Delivery"])
def create_delivery_route(order_id: int, customer=Depends(require_role("restaurant-owner", "admin"))):
    return _run_delivery_operation(delivery_services.create_delivery, order_id, customer)


@app.get("/orders/{order_id}/delivery", response_model=Delivery, tags=["Delivery"])
def retrieve_delivery_route(order_id: int, customer=Depends(require_role("customer", "restaurant-owner", "admin"))):
    return _run_delivery_operation(delivery_services.retrieve_delivery, order_id, customer)


@app.patch("/orders/{order_id}/delivery/driver", response_model=Delivery, tags=["Delivery"])
def assign_driver_route(order_id: int, assignment: DriverAssignment, customer=Depends(require_role("restaurant-owner", "admin"))):
    return _run_delivery_operation(delivery_services.assign_driver, order_id, customer, assignment.driver_id)


@app.patch("/orders/{order_id}/delivery/status", response_model=Delivery, tags=["Delivery"])
def update_delivery_progress_route(order_id: int, progress: DeliveryProgress, customer=Depends(require_role("restaurant-owner", "admin"))):
    return _run_delivery_operation(delivery_services.update_delivery_progress, order_id, customer, progress.status)


@app.post("/orders/{order_id}/delivery/complete", response_model=Delivery, tags=["Delivery"])
def complete_delivery_route(order_id: int, customer=Depends(require_role("restaurant-owner", "admin"))):
    return _run_delivery_operation(delivery_services.complete_delivery, order_id, customer)

@app.get(
    "/reports/revenue-by-restaurant",
    response_model=RevenueReport,
    summary="Revenue by restaurant",
    description="Returns revenue from delivered orders.",
    tags=["Reporting"]
)
async def revenue_by_restaurant_route():
    return {"revenue_by_restaurant": get_revenue_by_restaurant()}

@app.get(
    "/reports/most-ordered-items",
    response_model=MostOrderedItemsReport,
    summary="Most-ordered menu items",
    description="Returns menu items ranked by ordered quantity.",
    tags=["Reporting"]
)
async def most_ordered_items_route():
    return {"most_ordered_items": get_most_ordered_items()}

@app.get(
    "/reports/orders-by-status",
    response_model=OrderStatusReport,
    summary="Order counts by status",
    description="Returns the number of orders in each status.",
    tags=["Reporting"]
)
async def orders_by_status_route():
    return {"order_counts": get_order_counts_by_status()}



# Basic frontend, served from the same origin as the API (open http://127.0.0.1:8000/ui/)
app.mount("/ui", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="ui")


"""Authentication and authorization rules for the API routes."""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from app.schemas.order import OrderStatus
from app.services.auth_services import decode_access_token
from app.services.order_services import retrieve_order
from app.services.user_services import get_user

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def _forbidden(detail: str) -> HTTPException:
    return HTTPException(status_code=403, detail=detail)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    """The signed-in user's profile. Customers also carry their id as `customerId`."""
    if credentials is None:
        raise _unauthorized("Not authenticated")

    try:
        subject = decode_access_token(credentials.credentials)["sub"]
        if not isinstance(subject, str) or not subject.isdecimal():
            raise ValueError("Invalid user ID")
        user_id = int(subject)
    except (InvalidTokenError, ValueError, KeyError, TypeError) as error:
        raise _unauthorized("Invalid or expired token") from error

    user = get_user(user_id)
    if user is None:
        raise _unauthorized("User not found")
    if not user.status:
        raise _unauthorized("Account is inactive")

    profile = user.model_dump()
    if user.role == "customer":
        profile["customerId"] = user.userId
    return profile


def require_role(*allowed_roles: str):
    def dependency(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            raise _forbidden("Insufficient role")
        return current_user

    return dependency


def require_customer_ownership(customer_id: int, current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "customer" or current_user["userId"] != customer_id:
        raise _forbidden("Customer access is not permitted")
    return current_user


def require_customer_history_access(
    customer_id: int,
    current_user: dict = Depends(require_role("customer", "admin")),
) -> dict:
    if current_user["role"] != "admin" and current_user["userId"] != customer_id:
        raise _forbidden("Customer order history access is not permitted")
    return current_user


def require_user_access(user_id: int, current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin" and current_user["userId"] != user_id:
        raise _forbidden("User access is not permitted")
    return current_user


def require_restaurant_ownership(
    restaurant_id: int,
    current_user: dict = Depends(require_role("admin", "restaurant-owner")),
) -> dict:
    if current_user["role"] != "admin" and current_user["restaurant_id"] != restaurant_id:
        raise _forbidden("Restaurant access is not permitted")
    return current_user


def check_order_access(order: dict, current_user: dict) -> None:
    """The single access rule for orders and their deliveries."""
    role = current_user["role"]
    if role == "admin":
        return
    if role == "customer" and order["customerId"] == current_user["userId"]:
        return
    if role == "restaurant-owner" and order["restaurant_id"] == current_user["restaurant_id"]:
        return
    raise _forbidden("Order access is not permitted")


def require_order_access(order_id: int, current_user: dict = Depends(get_current_user)) -> dict:
    """The order, if the signed-in user may access it."""
    order = retrieve_order(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    check_order_access(order, current_user)
    return order


def require_order_management(
    order_id: int,
    current_user: dict = Depends(require_role("admin", "restaurant-owner")),
) -> dict:
    require_order_access(order_id, current_user)
    return current_user


def require_order_status_access(
    new_status: OrderStatus,
    order: dict = Depends(require_order_access),
    current_user: dict = Depends(get_current_user),
) -> dict:
    if current_user["role"] == "customer" and new_status != OrderStatus.CANCELLED:
        raise _forbidden("Customers may only cancel their own orders")
    return current_user

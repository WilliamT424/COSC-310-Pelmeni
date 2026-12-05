import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services.auth_services import decode_access_token
from app.services.user_services import get_user
from app.services.order_services import retrieve_order


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    try:
        user_id = int(decode_access_token(credentials.credentials)["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise unauthorized

    user = get_user(user_id)
    if user is None or not user.status:
        raise unauthorized

    profile = user.model_dump()
    if user.role == "customer":
        profile["customerId"] = user.userId
    return profile


def require_customer_ownership(
    customer_id: int,
    current_user: dict = Depends(get_current_user),
) -> dict:
    if current_user["role"] != "customer" or current_user["userId"] != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer access is not permitted",
        )
    return current_user


def require_user_access(
    user_id: int,
    current_user: dict = Depends(get_current_user),
) -> dict:
    if current_user["userId"] != user_id and current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User access is not permitted",
        )
    return current_user


def require_role(*allowed_roles: str):
    def dependency(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role",
            )
        return current_user

    return dependency

def require_restaurant_ownership(
    restaurant_id: int,
    current_user: dict = Depends(
        require_role("admin", "restaurant-owner")
    ),
) -> dict:

    if current_user["role"] == "admin":
        return current_user

    if current_user["restaurant_id"] != restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restaurant access is not permitted",
        )

    return current_user

def check_order_access(order: dict, current_user: dict) -> None:
    role = current_user["role"]

    if role == "admin":
        return

    if role == "customer":
        if order["customerId"] == current_user["userId"]:
            return

    if role == "restaurant-owner":
        if order["restaurant_id"] == current_user["restaurant_id"]:
            return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Order access is not permitted",
    )

def require_order_access(
    order_id: int,
    current_user: dict = Depends(get_current_user),
) -> dict:

    order = retrieve_order(order_id)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    check_order_access(order, current_user)

    return order

def require_order_management(
    order_id: int,
    current_user: dict = Depends(
        require_role("admin", "restaurant-owner")
    ),
) -> dict:

    order = retrieve_order(order_id)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    check_order_access(order, current_user)

    return current_user

def require_order_status_access(
    new_status: str,
    order: dict = Depends(require_order_access),
    current_user: dict = Depends(get_current_user),
) -> dict:

    if current_user["role"] == "customer":
        if new_status != "cancelled":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Customers can only request order cancellation",
            )

    return current_user

def require_customer_history_access(
    customer_id: int,
    current_user: dict = Depends(
        require_role("customer", "admin")
    ),
) -> dict:

    if current_user["role"] == "admin":
        return current_user

    if current_user["userId"] != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer order history access is not permitted",
        )

    return current_user


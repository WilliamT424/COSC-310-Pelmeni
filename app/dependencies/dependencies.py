import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services.auth_services import decode_access_token
from app.services.user_services import get_user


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

    return {
        "userId": user.userId,
        # Commerce routes retain customerId as their customer-role identifier.
        "customerId": user.userId,
        "name": user.name,
        "email": user.email,
        "deliveryAddress": user.deliveryAddress.model_dump(),
        "status": user.status,
        "role": user.role,
    }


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

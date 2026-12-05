from fastapi import Depends, HTTPException
from jwt import InvalidTokenError
from app.services.auth_services import decode_access_token
from app.repositories.customer_repositories import read_customer_json_file

from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token = credentials.credentials

    try:
        token_data = decode_access_token(token)
        customer_id = token_data["sub"]

        if not isinstance(customer_id, str) or not customer_id.isdecimal():
            raise ValueError("Invalid customer ID")

        customer_id = int(customer_id)

    except (InvalidTokenError, ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    customers = read_customer_json_file(customer_id)

    if not customers:
        raise HTTPException(
            status_code=401,
            detail="Customer not found"
        )

    customer = customers[0]

    if customer["status"] is False:
        raise HTTPException(
            status_code=401,
            detail="Account is inactive"
        )

    return customer


def require_customer_ownership(customer_id: int,customer=Depends(get_current_user)):
    if customer["customerId"] != customer_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another customer's account"
        )

    return customer

def get_user_role(user: dict) -> str:
    return "manager" if user.get("role") == "manager" else "customer"


def require_manager(user=Depends(get_current_user)):
    if get_user_role(user) != "manager":
        raise HTTPException(status_code=403, detail="Manager access required")
    return user

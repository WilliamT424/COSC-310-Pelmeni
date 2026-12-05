from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from app.schemas.customer import Customer
from app.services.auth_services import decode_access_token
from app.services.customer_services import retrieve_customer

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> Customer:
    if credentials is None:
        raise _unauthorized("Not authenticated")

    try:
        subject = decode_access_token(credentials.credentials)["sub"]
        if not isinstance(subject, str) or not subject.isdecimal():
            raise ValueError("Invalid customer ID")
        customer_id = int(subject)
    except (InvalidTokenError, ValueError, KeyError, TypeError) as error:
        raise _unauthorized("Invalid or expired token") from error

    customer = retrieve_customer(customer_id)
    if customer is None:
        raise _unauthorized("Customer not found")
    if not customer.status:
        raise _unauthorized("Account is inactive")

    return customer


def require_customer_ownership(customer_id: int, customer: Customer = Depends(get_current_user)) -> Customer:
    if customer.customerId != customer_id:
        raise HTTPException(status_code=403, detail="You cannot access another customer's account")

    return customer

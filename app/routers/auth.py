from fastapi import APIRouter, Depends, HTTPException

from app.dependencies.dependencies import get_current_user
from app.schemas.auth import LoginRequest, Token
from app.schemas.customer import Customer
from app.services.auth_services import authenticate_user, create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=Token, responses={401: {"description": "Incorrect email or password"}})
def login(credentials: LoginRequest):
    customer = authenticate_user(credentials.email, credentials.password)
    if customer is None:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return {"access_token": create_access_token(customer["customerId"]), "token_type": "bearer"}


@router.get("/me")
def get_my_account(customer: Customer = Depends(get_current_user)):
    return customer.model_dump(include={"customerId", "name", "email"})

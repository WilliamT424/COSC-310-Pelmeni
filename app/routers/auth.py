from fastapi import APIRouter, Depends, HTTPException

from app.dependencies.dependencies import get_current_user
from app.schemas.auth import LoginRequest, Token
from app.services.auth_services import authenticate_user, create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=Token, responses={401: {"description": "Incorrect email or password"}})
def login(credentials: LoginRequest):
    user = authenticate_user(credentials.email, credentials.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return {"access_token": create_access_token(user["userId"]), "token_type": "bearer"}


@router.get("/me")
def get_my_account(user: dict = Depends(get_current_user)):
    fields = ["userId", "name", "email", "role"]
    if user["role"] == "restaurant-owner":
        fields.append("restaurant_id")
    return {field: user[field] for field in fields}

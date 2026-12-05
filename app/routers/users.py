from fastapi import APIRouter, Depends

from app.dependencies.dependencies import require_user_access
from app.schemas.user import User, UserCreate, UserUpdate
from app.services import user_services

router = APIRouter(prefix="/users", tags=["Users"])

ACCESS_ERRORS = {403: {"description": "User access is not permitted"}, 404: {"description": "User not found"}}


@router.get(
    "/{user_id}",
    response_model=User,
    summary="Get a user",
    description="Returns a user profile, role, delivery address, and account status.",
    responses=ACCESS_ERRORS,
    dependencies=[Depends(require_user_access)],
)
def get_user(user_id: int):
    user = user_services.get_user(user_id)
    if user is None:
        raise user_services.UserNotFound("User not found")
    return user


@router.post(
    "",
    status_code=201,
    response_model=User,
    summary="Create a user",
    description="Creates a user with the customer role. The user ID is assigned by the server.",
    responses={409: {"description": "Email already registered"}, 422: {"description": "Invalid user data"}},
)
def create_user(new_user: UserCreate):
    return user_services.register_new_user(new_user)


@router.patch(
    "/{user_id}",
    response_model=User,
    summary="Update a user",
    description="Updates only the provided profile and delivery-address fields. The role cannot be changed.",
    responses={**ACCESS_ERRORS, 409: {"description": "Email already in use"},
               422: {"description": "Invalid user data"}},
    dependencies=[Depends(require_user_access)],
)
def update_user(user_id: int, updates: UserUpdate):
    return user_services.update_user(user_id, updates.model_dump(exclude_unset=True))


@router.post(
    "/{user_id}/deactivate",
    response_model=User,
    summary="Deactivate a user",
    description="Marks a user account inactive without deleting its record.",
    responses=ACCESS_ERRORS,
    dependencies=[Depends(require_user_access)],
)
def deactivate_user(user_id: int):
    return user_services.deactivate_user(user_id)

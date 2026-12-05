from fastapi import APIRouter, Depends

from app.dependencies.dependencies import require_customer_ownership
from app.schemas.customer import Customer, CustomerCreate, CustomerUpdate
from app.services import customer_services

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get(
    "/{customer_id}",
    response_model=Customer,
    summary="Get a customer",
    description="Returns a single customer by their ID.",
)
def get_customer(customer: Customer = Depends(require_customer_ownership)):
    return customer


@router.post(
    "",
    status_code=201,
    response_model=Customer,
    summary="Create a customer",
    description="Creates a customer and persists it. The id is assigned by the server.",
    responses={409: {"description": "Email already registered"}, 422: {"description": "Invalid customer data"}},
)
def create_customer(new_customer: CustomerCreate):
    return customer_services.register_new_customer(new_customer)


@router.patch(
    "/{customer_id}",
    response_model=Customer,
    summary="Update a customer",
    description="Updates only the provided fields of an existing customer.",
    responses={409: {"description": "Email already in use"}, 422: {"description": "Invalid customer data"}},
    dependencies=[Depends(require_customer_ownership)],
)
def update_customer(customer_id: int, updates: CustomerUpdate):
    return customer_services.update_customer(customer_id, updates.model_dump(exclude_unset=True))


@router.patch(
    "/{customer_id}/deactivate",
    response_model=Customer,
    summary="Deactivate a customer",
    description="Deactivates an existing customer.",
    dependencies=[Depends(require_customer_ownership)],
)
def deactivate_customer(customer_id: int):
    return customer_services.deactivate_customer(customer_id)

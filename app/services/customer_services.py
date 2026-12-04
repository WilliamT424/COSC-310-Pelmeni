from app.schemas.customer import Customer, Address, CustomerCreate
from app.repositories.customer_repositories import read_all_customers_json_file, read_customer_json_file, write_customer_json_file
from app.services.passwords import hash_password

class DuplicateEmail(Exception):
    """Another customer already uses this email address."""


def create_customer(customerData: CustomerCreate, address: Address, status: bool = True) -> Customer:

    current_customers = read_all_customers_json_file()
    customer_id = max([customer["customerId"] for customer in current_customers], default=0) + 1

    return Customer(
        customerId=customer_id,
        name=customerData.name,
        email=customerData.email,
        deliveryAddress=address,
        status=status
    )

def create_address(street: str, city: str, province: str, postal_code: str, country: str) -> Address:   
    return Address(
        street=street,
        city=city,
        province=province,
        postal_code=postal_code,
        country=country
    )


def register_new_customer(customer: CustomerCreate):
    all_customers = read_all_customers_json_file()
    if any(c["email"] == customer.email for c in all_customers):
        raise DuplicateEmail("Please update your existing account instead of creating a new one.")
    
    delivery_address = create_address(customer.street, customer.city, customer.province, customer.postal_code, customer.country)
    customer_data = create_customer(customer, delivery_address)
    saved_data = customer_data.model_dump()
    saved_data["hashed_password"] = hash_password(customer.password)
    write_customer_json_file(customer_data.customerId, saved_data)
    return customer_data


def retrieve_customer(customer_id: int):
    customer_data = read_customer_json_file(customer_id)
    if customer_data:
        return Customer(**customer_data[0])
    return None


def update_customer(customer_id: int, update_data: dict):

    customer_data = read_customer_json_file(customer_id)
    if not customer_data:
        return None

    customer_data = customer_data[0]

    email = update_data.get("email")
    if email is not None and any(
        c["email"] == email and c["customerId"] != customer_id for c in read_all_customers_json_file()
    ):
        raise DuplicateEmail("Another account already uses this email address.")

    for key, value in update_data.items():
        if key == "street" or key == "city" or key == "province" or key == "postal_code" or key == "country":
            customer_data["deliveryAddress"].update({key: value})
        else:
            customer_data[key] = value

    updated = Customer(**customer_data)  # validate before persisting
    write_customer_json_file(customer_id, customer_data)

    return updated

def deactivate_customer(customer_id: int):
    customer_data = read_customer_json_file(customer_id)
    if not customer_data:
        return None

    customer_data = customer_data[0]
    customer_data["status"] = False

    write_customer_json_file(customer_id, customer_data)
    
    return Customer(**customer_data)

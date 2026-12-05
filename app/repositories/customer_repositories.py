from collections.abc import Callable

from app.repositories.json_storage import DATA_DIR, JsonStore, next_id

CUSTOMERS_FILE = DATA_DIR / "customers.json"
_store = JsonStore()


class EmailTaken(Exception):
    pass


# File paths are resolved at call time so tests can point CUSTOMERS_FILE at a temp copy
def read_customers_file(file_path=None) -> list[dict]:
    return _store.read(file_path or CUSTOMERS_FILE)


def write_customers_file(data, file_path=None):
    _store.write(data, file_path or CUSTOMERS_FILE)


def _find(customers: list[dict], customer_id: int) -> dict | None:
    return next((c for c in customers if c["customerId"] == customer_id), None)


def _find_by_email(customers: list[dict], email: str) -> dict | None:
    # Email addresses are compared without regard to case or surrounding spaces
    wanted = email.strip().casefold()
    return next((c for c in customers if c["email"].strip().casefold() == wanted), None)


def get_customer(customer_id: int) -> dict | None:
    return _find(read_customers_file(), customer_id)


def get_customer_by_email(email: str) -> dict | None:
    return _find_by_email(read_customers_file(), email)


def add_customer(customer_data: dict) -> dict:
    """Store a new customer under the next free id. Raises EmailTaken."""
    with _store.lock:
        customers = read_customers_file()
        if _find_by_email(customers, customer_data["email"]) is not None:
            raise EmailTaken(customer_data["email"])
        customer = {"customerId": next_id(customers, "customerId"), **customer_data}
        customers.append(customer)
        write_customers_file(customers)
        return customer


def modify_customer(customer_id: int, change: Callable[[dict], None]) -> dict | None:
    """Apply `change` to a stored customer and save. Nothing is saved if it raises.

    Returns None if the customer doesn't exist. Raises EmailTaken if the change takes another
    customer's email address.
    """
    with _store.lock:
        customers = read_customers_file()
        customer = _find(customers, customer_id)
        if customer is None:
            return None
        previous_email = customer.get("email")
        change(customer)
        if customer.get("email") != previous_email:
            others = [c for c in customers if c["customerId"] != customer_id]
            if _find_by_email(others, customer["email"]) is not None:
                raise EmailTaken(customer["email"])
        write_customers_file(customers)
        return customer

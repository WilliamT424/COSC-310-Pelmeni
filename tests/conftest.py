import os
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-that-is-at-least-32-bytes-long")

import hashlib  # noqa: E402
import json  # noqa: E402
from copy import deepcopy  # noqa: E402
from pathlib import Path  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.repositories import (  # noqa: E402
    cart_repository, menu_repositories, order_repository, restaurant_repositories, user_repositories,
)
from auth_support import (  # noqa: E402
    ADMIN_EMAIL, CASEY_EMAIL, MORGAN_EMAIL, OTHER_CUSTOMER_EMAIL, bearer, sample_users, token_for,
)

SAMPLE_RESTAURANTS = [
    {"id": 101, "name": "Test Bistro", "rating": 4, "cuisine": "Test", "deliveryTime": 25},
    {"id": 102, "name": "Mock Diner", "rating": 5, "cuisine": "Test", "deliveryTime": 15},
]

SAMPLE_MENUS = [
    {"id": 1, "restaurant_id": 101, "name": "Test Bistro Menu", "items":
     [
         {"id": 1, "name": "Test Burger", "description": "A sample burger", "price": 9.99, "available": True},
         {"id": 2, "name": "Test Fries", "description": "A sample side", "price": 3.99, "available": False}
     ]
     }
]


@pytest.fixture
def sample_restaurants():
    return deepcopy(SAMPLE_RESTAURANTS)


@pytest.fixture
def sample_menus():
    return deepcopy(SAMPLE_MENUS)


@pytest.fixture(autouse=True)
def data_files(tmp_path, monkeypatch, sample_restaurants, sample_menus):
    """Point every repository at its own temporary data file, so no test can touch data/."""
    contents = {
        "restaurants": (restaurant_repositories, "RESTAURANTS_FILE", sample_restaurants),
        "menus": (menu_repositories, "MENUS_FILE", sample_menus),
        "users": (user_repositories, "USERS_FILE", sample_users()),
        "carts": (cart_repository, "CARTS_FILE", []),
        "orders": (order_repository, "ORDERS_FILE", []),
    }
    paths = {}
    for name, (repository, constant, data) in contents.items():
        paths[name] = tmp_path / f"{name}.json"
        paths[name].write_text(json.dumps(data))
        monkeypatch.setattr(repository, constant, paths[name])
    return paths


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_client():
    """A client for tests that sign in as one of the sample users."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def isolated_users(data_files):
    return data_files["users"]


@pytest.fixture(scope="session", autouse=True)
def real_data_files_untouched():
    data_dir = Path(__file__).resolve().parent.parent / "data"

    def digest():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in data_dir.glob("*.json")}

    before = digest()
    yield
    assert digest() == before, "A test modified a file in data/; tests must use temp copies"


@pytest.fixture
def customer_headers(auth_client):
    return bearer(token_for(auth_client, CASEY_EMAIL))


@pytest.fixture
def manager_headers(auth_client):
    return bearer(token_for(auth_client, MORGAN_EMAIL))


@pytest.fixture
def admin_headers(auth_client):
    return bearer(token_for(auth_client, ADMIN_EMAIL))


@pytest.fixture
def other_customer_headers(auth_client):
    return bearer(token_for(auth_client, OTHER_CUSTOMER_EMAIL))


@pytest.fixture
def api(auth_client, customer_headers, data_files):
    """A client signed in as Casey, with empty carts and orders."""
    auth_client.headers.update(customer_headers)
    return auth_client


@pytest.fixture
def checkout_state(monkeypatch):
    state = {
        "customer": SimpleNamespace(
            userId=7,
            role="customer",
            status=True,
            deliveryAddress={
                "street": "123 Test Street",
                "city": "Kelowna",
                "province": "BC",
                "postal_code": "V1V 1V1",
                "country": "Canada",
            },
        ),
        "cart": {
            "id": 20,
            "customer_id": 7,
            "restaurant_id": 101,
            "items": [
                {
                    "menu_id": 3,
                    "menu_item_id": 5,
                    "name": "Old Pizza Name",
                    "price": 4.00,
                    "quantity": 2,
                }
            ],
        },
        "restaurant": {"id": 101, "name": "Test Bistro"},
        "menu_items": [
            {"id": 5, "name": "Fresh Pizza", "price": 12.50, "available": True}
        ],
        "orders": [],
        "saved": [],
        "cleared": [],
    }

    def find_menu_item(restaurant_id, menu_id, item_id):
        return next((item for item in state["menu_items"] if item["id"] == item_id), None)

    def fake_write(orders, file_path=None):
        state["orders"] = deepcopy(orders)
        state["saved"].append(deepcopy(orders))

    def fake_clear(customer_id, restaurant_id):
        state["cleared"].append((customer_id, restaurant_id))

    patches = {
        "app.services.user_services.get_user": lambda customer_id: state["customer"],
        "app.repositories.cart_repository.get_cart": lambda customer_id, restaurant_id: state["cart"],
        "app.services.checkout_services.get_restaurant": lambda restaurant_id: state["restaurant"],
        "app.services.checkout_services.get_menu_item": find_menu_item,
        "app.repositories.order_repository.read_orders_file": lambda file_path=None: deepcopy(state["orders"]),
        "app.repositories.order_repository.write_orders_file": fake_write,
        "app.services.cart_services.clear_cart": fake_clear,
    }
    for target, replacement in patches.items():
        monkeypatch.setattr(target, replacement)
    return state

"""Regression tests: bad input is rejected with a clear error and nothing is written."""
import json

import pytest

import app.repositories.cart_repository as cart_repository
import app.repositories.menu_repositories as menu_repositories
import app.repositories.order_repository as order_repository
import app.services.checkout_services as checkout_services
from auth_support import CASEY_EMAIL, CASEY_ID, OTHER_CUSTOMER_EMAIL

ACCOUNT = f"/users/{CASEY_ID}"
CUSTOMER_PATH = f"/customers/{CASEY_ID}"
CART = f"{CUSTOMER_PATH}/cart"
ITEM = "/restaurants/101/menus/1/items/1"

REGISTRATION = {
    "name": "New Person", "email": "new.person@example.com", "password": "password123",
    "street": "1 Street", "city": "Kelowna", "province": "BC", "postal_code": "V1V 1V1", "country": "Canada",
}

ORDER = {
    "orderId": 1, "customerId": CASEY_ID, "restaurant_id": 202, "restaurant_name": "Test Bistro",
    "deliveryAddress": {
        "street": "1 Test Street", "city": "Kelowna", "province": "BC",
        "postal_code": "V1V 1V1", "country": "Canada",
    },
    "items": [], "subtotal": 10.0, "total": 10.0, "status": "pending",
    "created_at": "2026-11-26T00:00:00+00:00",
}


@pytest.fixture
def data_files(tmp_path, monkeypatch):
    carts, orders = tmp_path / "carts.json", tmp_path / "orders.json"
    carts.write_text("[]")
    orders.write_text("[]")
    monkeypatch.setattr(cart_repository, "CARTS_FILE", carts)
    for name in ("read_orders_file", "write_orders_file", "get_order", "get_orders_by_customer"):
        monkeypatch.setattr(getattr(order_repository, name), "__defaults__", (orders,))
    return carts, orders


@pytest.mark.parametrize("field", ["name", "email", "street", "city", "province", "postal_code", "country"])
def test_null_customer_update_is_rejected_and_not_saved(auth_client, customer_headers, isolated_users, field):
    before = isolated_users.read_text()

    response = auth_client.patch(ACCOUNT, json={field: None}, headers=customer_headers)

    assert response.status_code == 422
    assert isolated_users.read_text() == before
    assert auth_client.get(ACCOUNT, headers=customer_headers).status_code == 200


@pytest.mark.parametrize("field", ["name", "description", "price", "available"])
def test_null_menu_item_update_is_rejected_and_not_saved(auth_client, manager_headers, field):
    before = menu_repositories.MENUS_FILE.read_text()

    response = auth_client.patch(ITEM, json={field: None}, headers=manager_headers)

    assert response.status_code == 422
    assert menu_repositories.MENUS_FILE.read_text() == before
    assert auth_client.get(ITEM).status_code == 200


@pytest.mark.parametrize("method", ["post", "get"])
@pytest.mark.parametrize("query, status", [("", 422), ("?restaurant_id=9999", 404)])
def test_cart_requires_an_existing_restaurant(auth_client, customer_headers, data_files, method, query, status):
    response = getattr(auth_client, method)(CART + query, headers=customer_headers)

    assert response.status_code == status
    assert json.loads(data_files[0].read_text()) == []


def test_duplicate_email_registration_returns_409(auth_client, isolated_users):
    before = isolated_users.read_text()

    response = auth_client.post("/users", json={**REGISTRATION, "email": CASEY_EMAIL})
    response = auth_client.post("/users", json={**REGISTRATION, "email": CASEY_EMAIL})

    assert response.status_code == 409
    assert isolated_users.read_text() == before


def test_taking_another_customers_email_returns_409(auth_client, customer_headers, isolated_users):
    before = isolated_users.read_text()

    response = auth_client.patch(ACCOUNT, json={"email": OTHER_CUSTOMER_EMAIL}, headers=customer_headers)

    assert response.status_code == 409
    assert isolated_users.read_text() == before


def test_resubmitting_own_email_is_allowed(auth_client, customer_headers):
    response = auth_client.patch(ACCOUNT, json={"email": CASEY_EMAIL}, headers=customer_headers)

    assert response.status_code == 200


def test_other_customer_cannot_change_order_status(auth_client, other_customer_headers, data_files):
    orders = data_files[1]
    orders.write_text(json.dumps([ORDER]))

    response = auth_client.patch("/orders/1/status?new_status=cancelled", headers=other_customer_headers)

    assert response.status_code == 403
    assert json.loads(orders.read_text()) == [ORDER]


def test_retry_after_failed_cart_clear_creates_second_order(auth_client, customer_headers, data_files, monkeypatch):
    """Documents a known limitation (see README): orders and carts are saved in separate files."""
    item = {"restaurant_id": 101, "menu_id": 1, "menu_item_id": 1, "quantity": 1}
    assert auth_client.post(f"{CART}/items", json=item, headers=customer_headers).status_code == 200

    def fail_clear(customer_id, restaurant_id):
        raise OSError("simulated persistence failure")

    monkeypatch.setattr(checkout_services, "clear_cart", fail_clear)
    checkout = f"{CUSTOMER_PATH}/checkout?restaurant_id=101"

    assert auth_client.post(checkout, headers=customer_headers).status_code == 201
    assert auth_client.post(checkout, headers=customer_headers).status_code == 201
    assert len(json.loads(data_files[1].read_text())) == 2
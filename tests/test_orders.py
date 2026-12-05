"""API tests for order retrieval and historical order snapshots.

Tests use isolated sample user, restaurant, and menu data. Orders retain the
customer-role user's ID and snapshot item details and delivery address at
checkout, so later catalog or profile changes cannot rewrite that history.
"""

import pytest
from fastapi.testclient import TestClient

import app.main as api_module
from app.repositories import menu_repositories
import app.services.restaurant_services as restaurant_services
from app.main import app
from app.schemas.user import Address, Customer
import app.services.order_services as order_services
from app.dependencies.dependencies import get_current_user

CUSTOMER_ID = 600


@pytest.fixture
def sample_menu_catalog(sample_menus):
    # Copy nested item data so changing the catalog in a test cannot touch shared
    # fixtures or the committed data/menus.json file.
    return [
        {
            **menu,
            "items": [dict(item, available=True) for item in menu["items"]],
        }
        for menu in sample_menus
    ]


@pytest.fixture
def sample_user():
    return Customer(
        userId=CUSTOMER_ID,
        name="Order Test Customer",
        email="order-test@example.com",
        deliveryAddress=Address(
            street="100 Sample Street",
            city="Kelowna",
            province="BC",
            postal_code="V1Y 1A1",
            country="Canada",
        ),
        status=True,
    )


@pytest.fixture
def second_sample_user(sample_user):
    return sample_user.model_copy(
        update={
            "userId": sample_user.userId + 1,
            "email": "second-order-test@example.com",
        }
    )


@pytest.fixture
def sample_orders():
    return [
        {
            "orderId": 1,
            "customerId": CUSTOMER_ID,
            "restaurant_id": 101,
            "restaurant_name": "Zakura",
            "deliveryAddress": {
                "street": "100 Sample Street",
                "city": "Kelowna",
                "province": "BC",
                "postal_code": "V1Y 1A1",
                "country": "Canada",
            },
            "items": [],
            "subtotal": 10.0,
            "total": 10.0,
            "status": "pending",
            "created_at": "2026-11-26T00:00:00+00:00",
        }
    ]


@pytest.fixture
def client(
    monkeypatch,
    sample_restaurants,
    sample_menu_catalog,
    sample_user,
    second_sample_user,
    sample_orders,
):
    monkeypatch.setattr(
        restaurant_services, "read_json_file", lambda: sample_restaurants
    )

    monkeypatch.setattr(
        menu_repositories, "read_menus_file", lambda: sample_menu_catalog
    )

    monkeypatch.setattr(
        api_module,
        "get_user",
        lambda user_id: {
            user.userId: user
            for user in (sample_user, second_sample_user)
        }.get(user_id),
    )

    monkeypatch.setattr(
        order_services, "read_orders_file", lambda: sample_orders
    )

    monkeypatch.setattr(
        order_services,
        "write_orders_file",
        lambda orders: sample_orders.__setitem__(slice(None), orders),
    )

    monkeypatch.setattr(
        order_services,
        "get_order",
        lambda order_id: next(
            (order for order in sample_orders if order["orderId"] == order_id),
            None,
        ),
    )

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: {
        "userId": sample_user.userId,
        "customerId": sample_user.userId,
        "role": "customer",
        "status": True,
    })

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_client(client, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: {
        "userId": 700,
        "role": "admin",
        "status": True,
    })

    return client


@pytest.fixture
def restaurant_owner_client(client, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: {
        "userId": 2,
        "role": "restaurant-owner",
        "restaurant_id": 101,
        "status": True,
    })

    return client


@pytest.fixture
def other_restaurant_owner_client(client, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: {
        "userId": 3,
        "role": "restaurant-owner",
        "restaurant_id": 102,
        "status": True,
    })

    return client


def test_retrieving_unknown_order_returns_404(client):
    response = client.get("/orders/999999")

    assert response.status_code == 404


def test_updating_order_status(admin_client):
    response = admin_client.patch("/orders/1/status?new_status=confirmed")

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"


def test_cancelling_pending_order(client):
    response = client.patch("/orders/1/status?new_status=cancelled")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["orderId"] == 1


def test_cancelling_preparing_order_returns_409(admin_client):
    assert admin_client.patch(
        "/orders/1/status?new_status=confirmed"
    ).status_code == 200

    assert admin_client.patch(
        "/orders/1/status?new_status=preparing"
    ).status_code == 200

    response = admin_client.patch("/orders/1/status?new_status=cancelled")

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot transition order from 'preparing' to 'cancelled'"


def test_invalid_order_status_transition_returns_409(admin_client):
    assert admin_client.patch(
        "/orders/1/status?new_status=confirmed"
    ).status_code == 200

    response = admin_client.patch("/orders/1/status?new_status=delivered")

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot transition order from 'confirmed' to 'delivered'"


def test_updating_unknown_order_status_returns_404(admin_client):
    response = admin_client.patch(
        "/orders/999999/status?new_status=confirmed"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_cancelled_order_remains_retrievable(client):
    assert client.patch(
        "/orders/1/status?new_status=cancelled"
    ).status_code == 200

    response = client.get("/orders/1")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["orderId"] == 1
    assert response.json()["customerId"] == CUSTOMER_ID


def test_delivered_order_remains_retrievable(client, sample_orders):
    sample_orders[0]["status"] = "delivered"

    response = client.get("/orders/1")

    assert response.status_code == 200
    assert response.json()["status"] == "delivered"
    assert response.json()["orderId"] == 1
    assert response.json()["customerId"] == CUSTOMER_ID


def test_restaurant_owner_can_update_own_restaurant_order(
    restaurant_owner_client,
):
    response = restaurant_owner_client.patch(
        "/orders/1/status?new_status=confirmed"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"


def test_restaurant_owner_cannot_update_another_restaurant_order(
    other_restaurant_owner_client,
):
    response = other_restaurant_owner_client.patch(
        "/orders/1/status?new_status=confirmed"
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Order access is not permitted"
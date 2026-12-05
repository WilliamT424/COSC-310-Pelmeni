import pytest
import jwt
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.dependencies import dependencies
from app.dependencies.dependencies import get_current_user
from app.services.auth_services import create_access_token, SECRET_KEY
from app.repositories import order_repository
from app.schemas.user import Admin


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def customer():
    return {
        "userId": 1,
        "customerId": 1,
        "role": "customer",
        "status": True
    }


@pytest.fixture
def another_customer():
    return {
        "userId": 2,
        "customerId": 2,
        "role": "customer",
        "status": True
    }


@pytest.fixture
def restaurant_owner():
    return {
        "userId": 11,
        "role": "restaurant-owner",
        "restaurant_id": 1,
        "status": True
    }


@pytest.fixture
def another_restaurant_owner():
    return {
        "userId": 12,
        "role": "restaurant-owner",
        "restaurant_id": 2,
        "status": True
    }


@pytest.fixture
def admin():
    return {
        "userId": 13,
        "role": "admin",
        "status": True
    }


@pytest.fixture
def login_as():
    previous_override = app.dependency_overrides.get(
        get_current_user
    )

    def login(user):
        app.dependency_overrides[get_current_user] = (
            lambda: user
        )

    yield login

    if previous_override is None:
        app.dependency_overrides.pop(
            get_current_user, None
        )
    else:
        app.dependency_overrides[get_current_user] = (
            previous_override
        )


@pytest.fixture
def mock_order(monkeypatch):

    orders = {
        1: {
            "order_id": 1,
            "customerId": 1,
            "restaurant_id": 1,
            "status": "pending"
        },
        2: {
            "order_id": 2,
            "customerId": 2,
            "restaurant_id": 2,
            "status": "pending"
        }
    }

    monkeypatch.setattr(
        dependencies,
        "retrieve_order",
        lambda order_id: orders.get(order_id)
    )

    return orders


@pytest.fixture
def mock_reporting_orders(monkeypatch):
    orders = [
        {
            "customerId": 1,
            "restaurant_id": 1,
            "restaurant_name": "Restaurant One",
            "status": "delivered",
            "total": "50.00",
            "items": [
                {
                    "menu_id": 1,
                    "menu_item_id": 1,
                    "name": "Pelmeni",
                    "quantity": 2
                }
            ]
        },
        {
            "customerId": 2,
            "restaurant_id": 2,
            "restaurant_name": "Restaurant Two",
            "status": "delivered",
            "total": "80.00",
            "items": [
                {
                    "menu_id": 2,
                    "menu_item_id": 2,
                    "name": "Pizza",
                    "quantity": 3
                }
            ]
        }
    ]

    monkeypatch.setattr(
        order_repository,
        "read_orders_file",
        lambda file_path=None: orders
    )

    monkeypatch.setattr(
        order_repository,
        "get_orders_by_restaurant",
        lambda restaurant_id: [
            order for order in orders
            if order["restaurant_id"] == restaurant_id
        ]
    )

    return orders


def test_customer_cannot_create_restaurant(client, login_as, customer):
    login_as(customer)
    response = client.post("/restaurants", json={})

    assert response.status_code == 403


def test_owner_cannot_create_restaurant(client, login_as, restaurant_owner):
    login_as(restaurant_owner)
    response = client.post("/restaurants", json={})

    assert response.status_code == 403


def test_unauthenticated_cannot_create_restaurant(client):
    response = client.post("/restaurants", json={})

    assert response.status_code == 401


def test_customer_cannot_update_restaurant(client, login_as, customer):
    login_as(customer)
    response = client.patch("/restaurants/1", json={"name": "Updated Restaurant"})

    assert response.status_code == 403


def test_owner_cannot_update_another_restaurant(client, login_as, restaurant_owner):
    login_as(restaurant_owner)
    response = client.patch("/restaurants/2", json={"name": "Updated Restaurant"})

    assert response.status_code == 403


def test_owner_can_manage_own_restaurant(restaurant_owner):
    result = dependencies.require_restaurant_ownership(restaurant_id=1, current_user=restaurant_owner)

    assert result == restaurant_owner


def test_admin_can_manage_any_restaurant(admin):
    for restaurant_id in [1, 2, 3]:
        result = dependencies.require_restaurant_ownership(restaurant_id=restaurant_id, current_user=admin)

        assert result == admin


def test_customer_cannot_add_menu_item(client, login_as, customer):
    login_as(customer)
    response = client.post("/restaurants/1/menus/1/items", json={})

    assert response.status_code == 403


def test_owner_cannot_add_item_to_another_restaurant(client, login_as, restaurant_owner):
    login_as(restaurant_owner)
    response = client.post("/restaurants/2/menus/1/items", json={})

    assert response.status_code == 403


def test_customer_cannot_update_menu_item(client, login_as, customer):
    login_as(customer)
    response = client.patch("/restaurants/1/menus/1/items/1", json={"price": 20.00})

    assert response.status_code == 403


def test_owner_cannot_update_another_restaurants_item(client, login_as, restaurant_owner):
    login_as(restaurant_owner)
    response = client.patch("/restaurants/2/menus/1/items/1", json={"price": 20.00})

    assert response.status_code == 403


def test_customer_cannot_access_another_profile(client, login_as, customer):
    login_as(customer)
    response = client.get("/users/2")

    assert response.status_code == 403


def test_owner_cannot_access_another_profile(client, login_as, restaurant_owner):
    login_as(restaurant_owner)
    response = client.get("/users/1")

    assert response.status_code == 403


def test_admin_can_access_other_user_accounts(admin):
    result = dependencies.require_user_access(user_id=1, current_user=admin)

    assert result == admin


def test_customer_cannot_access_another_cart(client, login_as, customer):
    login_as(customer)
    response = client.get("/customers/2/cart", params={"restaurant_id": 1})

    assert response.status_code == 403


def test_owner_cannot_access_customer_cart(client, login_as, restaurant_owner):
    login_as(restaurant_owner)
    response = client.get("/customers/1/cart", params={"restaurant_id": 1})

    assert response.status_code == 403


def test_admin_cannot_checkout_as_customer(client, login_as, admin):
    login_as(admin)
    response = client.post("/customers/1/checkout", params={"restaurant_id": 1})

    assert response.status_code == 403


def test_customer_cannot_checkout_another_customers_cart(client, login_as, customer):
    login_as(customer)
    response = client.post("/customers/2/checkout", params={"restaurant_id": 1})

    assert response.status_code == 403


def test_customer_can_access_own_order(customer, mock_order):
    result = dependencies.require_order_access(order_id=1, current_user=customer)

    assert result == mock_order[1]


def test_customer_cannot_access_another_order(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.get("/orders/2")

    assert response.status_code == 403


def test_owner_can_access_own_restaurants_order(restaurant_owner, mock_order):
    result = dependencies.require_order_access(order_id=1, current_user=restaurant_owner)

    assert result == mock_order[1]


def test_owner_cannot_access_another_restaurants_order(client, login_as, restaurant_owner, mock_order):
    login_as(restaurant_owner)
    response = client.get("/orders/2")

    assert response.status_code == 403


def test_admin_can_access_all_orders(admin, mock_order):
    for order_id in [1, 2]:
        result = dependencies.require_order_access(order_id=order_id, current_user=admin)

        assert result == mock_order[order_id]


def test_access_nonexistent_order(client, login_as, admin, mock_order):
    login_as(admin)
    response = client.get("/orders/999")

    assert response.status_code == 404


def test_customer_cannot_advance_order_status(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.patch("/orders/1/status", params={"new_status": "delivered"})

    assert response.status_code == 403


def test_customer_can_request_own_order_cancellation(customer, mock_order):
    result = dependencies.require_order_status_access(new_status="cancelled", order=mock_order[1], current_user=customer)

    assert result == customer


def test_customer_cannot_cancel_another_order(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.patch("/orders/2/status", params={"new_status": "cancelled"})

    assert response.status_code == 403


def test_owner_cannot_update_another_restaurants_order(client, login_as, restaurant_owner, mock_order):
    login_as(restaurant_owner)
    response = client.patch("/orders/2/status", params={"new_status": "preparing"})

    assert response.status_code == 403


def test_owner_can_manage_own_restaurants_order(restaurant_owner, mock_order):
    result = dependencies.require_order_management(order_id=1, current_user=restaurant_owner)

    assert result == restaurant_owner


def test_admin_can_manage_all_orders(admin, mock_order):
    for order_id in [1, 2]:
        result = dependencies.require_order_management(order_id=order_id, current_user=admin)

        assert result == admin


def test_customer_cannot_create_delivery(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.post("/orders/1/delivery")

    assert response.status_code == 403


def test_customer_cannot_assign_driver(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.patch("/orders/1/delivery/driver", json={"driver_id": 1})

    assert response.status_code == 403


def test_customer_cannot_update_delivery_progress(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.patch("/orders/1/delivery/status", json={"status": "delivered"})

    assert response.status_code == 403


def test_customer_cannot_complete_delivery(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.post("/orders/1/delivery/complete")

    assert response.status_code == 403


def test_customer_cannot_view_another_delivery(client, login_as, customer, mock_order):
    login_as(customer)
    response = client.get("/orders/2/delivery")

    assert response.status_code == 403


def test_owner_cannot_create_another_restaurants_delivery(client, login_as, restaurant_owner, mock_order):
    login_as(restaurant_owner)
    response = client.post("/orders/2/delivery")

    assert response.status_code == 403


def test_owner_cannot_assign_driver_to_another_restaurant(client, login_as, restaurant_owner, mock_order):
    login_as(restaurant_owner)
    response = client.patch("/orders/2/delivery/driver", json={"driver_id": 1})

    assert response.status_code == 403


def test_owner_cannot_complete_another_restaurants_delivery(client, login_as, restaurant_owner, mock_order):
    login_as(restaurant_owner)
    response = client.post("/orders/2/delivery/complete")

    assert response.status_code == 403


def test_owner_cannot_view_another_restaurants_delivery(client, login_as, restaurant_owner, mock_order):
    login_as(restaurant_owner)
    response = client.get("/orders/2/delivery")

    assert response.status_code == 403


@pytest.mark.parametrize(
    "endpoint",
    [
        "/reports/revenue-by-restaurant",
        "/reports/most-ordered-items",
        "/reports/orders-by-status"
    ]
)
def test_unauthenticated_cannot_access_reports(client, endpoint):
    response = client.get(endpoint)

    assert response.status_code == 401


@pytest.mark.parametrize(
    "endpoint",
    [
        "/reports/revenue-by-restaurant",
        "/reports/most-ordered-items",
        "/reports/orders-by-status"
    ]
)
def test_customer_cannot_access_reports(client, login_as, customer, endpoint):
    login_as(customer)
    response = client.get(endpoint)

    assert response.status_code == 403


@pytest.mark.parametrize(
    "endpoint",
    [
        "/reports/revenue-by-restaurant",
        "/reports/most-ordered-items",
        "/reports/orders-by-status"
    ]
)
def test_admin_can_access_reports(client, login_as, admin, mock_reporting_orders, endpoint):
    login_as(admin)
    response = client.get(endpoint)

    assert response.status_code == 200


@pytest.mark.parametrize(
    "endpoint",
    [
        "/reports/revenue-by-restaurant",
        "/reports/most-ordered-items",
        "/reports/orders-by-status"
    ]
)
def test_owner_can_access_reports(client, login_as, restaurant_owner, mock_reporting_orders, endpoint):
    login_as(restaurant_owner)
    response = client.get(endpoint)

    assert response.status_code == 200


def test_owner_cannot_see_other_restaurants_revenue(client, login_as, restaurant_owner, mock_reporting_orders):
    login_as(restaurant_owner)
    response = client.get("/reports/revenue-by-restaurant")

    assert response.status_code == 200

    data = response.json()["revenue_by_restaurant"]

    assert len(data) == 1
    assert data[0]["restaurant_id"] == 1
    assert float(data[0]["revenue"]) == 50.00


def test_owner_cannot_see_other_restaurants_items(client, login_as, restaurant_owner, mock_reporting_orders):
    login_as(restaurant_owner)
    response = client.get("/reports/most-ordered-items")

    assert response.status_code == 200

    data = response.json()["most_ordered_items"]

    assert len(data) == 1
    assert data[0]["restaurant_id"] == 1
    assert data[0]["quantity_ordered"] == 2


def test_owner_cannot_see_other_restaurants_order_counts(client, login_as, restaurant_owner, mock_reporting_orders):
    login_as(restaurant_owner)
    response = client.get("/reports/orders-by-status")

    assert response.status_code == 200
    assert response.json()["order_counts"] == {"delivered": 1}


def test_admin_sees_all_restaurants_revenue(client, login_as, admin, mock_reporting_orders):
    login_as(admin)
    response = client.get("/reports/revenue-by-restaurant")

    assert response.status_code == 200

    data = response.json()["revenue_by_restaurant"]

    assert len(data) == 2

    restaurant_ids = {
        restaurant["restaurant_id"]
        for restaurant in data
    }

    assert restaurant_ids == {1, 2}


def test_invalid_token_is_rejected(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer invalid-token"})

    assert response.status_code == 401


def test_missing_token_is_rejected(client):
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_expired_token_is_rejected(client):
    token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=30)
        },
        SECRET_KEY,
        algorithm="HS256"
    )

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_token_with_wrong_signature_is_rejected(client):
    token = jwt.encode(
        {
            "sub": "13",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=30)
        },
        "incorrect-secret-key",
        algorithm="HS256"
    )

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_token_for_nonexistent_user_is_rejected(client, monkeypatch):
    monkeypatch.setattr(dependencies, "get_user", lambda user_id: None)

    token = create_access_token(999)

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_deactivated_user_cannot_access_application(client, monkeypatch):
    inactive_user = Admin(
        userId=13,
        name="Test Admin",
        email="admin@example.com",
        status=False
    )

    monkeypatch.setattr(dependencies, "get_user", lambda user_id: inactive_user)

    token = create_access_token(13)

    response = client.get("/reports/revenue-by-restaurant", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_valid_token_is_accepted(client, monkeypatch):
    active_user = Admin(
        userId=13,
        name="Test Admin",
        email="admin@example.com",
        status=True
    )

    monkeypatch.setattr(dependencies, "get_user", lambda user_id: active_user)

    token = create_access_token(13)

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["userId"] == 13
    assert response.json()["role"] == "admin"

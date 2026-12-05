import pytest
from decimal import Decimal
from copy import deepcopy
from app.services import reporting_services
from fastapi.testclient import TestClient
from app.main import app
from app.dependencies.dependencies import get_current_user

@pytest.fixture
def sample_orders():
    return [
        {
            "orderId": 1,
            "restaurant_id": 1,
            "restaurant_name": "Pelmeni House",
            "status": "delivered",
            "total": 30.00,
            "items": [
                {
                    "menu_id": 1,
                    "menu_item_id": 1,
                    "name": "Pelmeni",
                    "quantity": 3
                }
            ]
        },
        {
            "orderId": 2,
            "restaurant_id": 1,
            "restaurant_name": "Pelmeni House",
            "status": "delivered",
            "total": 20.00,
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
            "orderId": 3,
            "restaurant_id": 2,
            "restaurant_name": "Sushi House",
            "status": "delivered",
            "total": 40.00,
            "items": [
                {
                    "menu_id": 1,
                    "menu_item_id": 1,
                    "name": "Sushi",
                    "quantity": 4
                }
            ]
        },
        {
            "orderId": 4,
            "restaurant_id": 1,
            "restaurant_name": "Pelmeni House",
            "status": "cancelled",
            "total": 100.00,
            "items": [
                {
                    "menu_id": 1,
                    "menu_item_id": 1,
                    "name": "Pelmeni",
                    "quantity": 10
                }
            ]
        },
        {
            "orderId": 5,
            "restaurant_id": 2,
            "restaurant_name": "Sushi House",
            "status": "pending",
            "total": 20.00,
            "items": [
                {
                    "menu_id": 1,
                    "menu_item_id": 1,
                    "name": "Sushi",
                    "quantity": 2
                }
            ]
        }
    ]

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_orders(monkeypatch, sample_orders):
    monkeypatch.setattr(reporting_services, "read_orders_file", lambda: sample_orders)

    monkeypatch.setattr(reporting_services, "get_orders_by_restaurant",
        lambda restaurant_id: [
            order for order in sample_orders
            if order["restaurant_id"] == restaurant_id
        ]
    )

@pytest.fixture
def admin_user():
    return {
        "userId": 13,
        "role": "admin",
        "status": True
    }

@pytest.fixture
def admin_access(admin_user):
    app.dependency_overrides[get_current_user] = (
        lambda: admin_user
    )

    try:
        yield
    finally:
        app.dependency_overrides.pop(
            get_current_user, None
        )

@pytest.fixture
def restaurant_owner():
    return {
        "userId": 11,
        "role": "restaurant-owner",
        "restaurant_id": 1,
        "status": True
    }

def test_revenue_by_restaurant(mock_orders, admin_user):
    result = reporting_services.get_revenue_by_restaurant(admin_user)

    assert len(result) == 2
    assert result[0]["restaurant_id"] == 1
    assert result[0]["revenue"] == Decimal("50.00")
    assert result[1]["restaurant_id"] == 2
    assert result[1]["revenue"] == Decimal("40.00")


def test_revenue_excludes_cancelled_orders(mock_orders, sample_orders, admin_user):
    sample_orders[:] = [
        order for order in sample_orders
        if order["status"] == "cancelled"
    ]
    result = reporting_services.get_revenue_by_restaurant(admin_user)
    assert result == []

def test_revenue_excludes_pending_orders(mock_orders, sample_orders, admin_user):
    sample_orders[:] = [
        order for order in sample_orders
        if order["status"] == "pending"
    ]
    result = reporting_services.get_revenue_by_restaurant(admin_user)
    assert result == []

def test_revenue_tie_handling(mock_orders, sample_orders, admin_user):
    sample_orders[2]["total"] = 50.00

    result = reporting_services.get_revenue_by_restaurant(admin_user)

    assert result[0]["revenue"] == Decimal("50.00")
    assert result[1]["revenue"] == Decimal("50.00")
    assert result[0]["restaurant_id"] == 1
    assert result[1]["restaurant_id"] == 2

def test_most_ordered_items(mock_orders, admin_user):
    result = reporting_services.get_most_ordered_items(admin_user)

    assert len(result) == 2
    assert result[0]["name"] == "Sushi"
    assert result[0]["quantity_ordered"] == 6
    assert result[1]["name"] == "Pelmeni"
    assert result[1]["quantity_ordered"] == 5

def test_most_ordered_items_excludes_cancelled(mock_orders, sample_orders, admin_user):
    sample_orders[:] = [
        order for order in sample_orders
        if order["status"] == "cancelled"
    ]
    result = reporting_services.get_most_ordered_items(admin_user)
    assert result == []

def test_items_from_different_restaurants_are_separate(mock_orders, admin_user):
    result = reporting_services.get_most_ordered_items(admin_user)

    assert len(result) == 2
    assert result[0]["menu_item_id"] == 1
    assert result[1]["menu_item_id"] == 1
    assert result[0]["restaurant_id"] != \
        result[1]["restaurant_id"]

def test_most_ordered_items_tie_handling(mock_orders,sample_orders, admin_user):
    sample_orders[4]["items"][0]["quantity"] = 1

    result = reporting_services.get_most_ordered_items(admin_user)

    assert result[0]["quantity_ordered"] == 5
    assert result[1]["quantity_ordered"] == 5
    assert result[0]["name"] == "Pelmeni"
    assert result[1]["name"] == "Sushi"

def test_order_counts_by_status(mock_orders, admin_user):
    result = reporting_services.get_order_counts_by_status(admin_user)

    assert result == {
        "delivered": 3,
        "cancelled": 1,
        "pending": 1
    }

def test_all_orders_are_counted(mock_orders, sample_orders, admin_user):
    result = reporting_services.get_order_counts_by_status(admin_user)
    assert sum(result.values()) == len(sample_orders)

def test_empty_revenue_report(mock_orders, sample_orders, admin_user):
    sample_orders.clear()
    result = reporting_services.get_revenue_by_restaurant(admin_user)
    assert result == []

def test_empty_items_report(mock_orders, sample_orders, admin_user):
    sample_orders.clear()
    result = reporting_services.get_most_ordered_items(admin_user)
    assert result == []

def test_empty_status_report(mock_orders, sample_orders, admin_user):
    sample_orders.clear()
    result = reporting_services.get_order_counts_by_status(admin_user)
    assert result == {}

def test_reporting_is_read_only(mock_orders, sample_orders, admin_user):
    original_orders = deepcopy(sample_orders)
    reporting_services.get_revenue_by_restaurant(admin_user)
    reporting_services.get_most_ordered_items(admin_user)
    reporting_services.get_order_counts_by_status(admin_user)
    assert sample_orders == original_orders

def test_revenue_updates_after_order_delivered(mock_orders, sample_orders, admin_user):
    before = reporting_services.get_revenue_by_restaurant(admin_user)
    sample_orders[4]["status"] = "delivered"
    after = reporting_services.get_revenue_by_restaurant(admin_user)

    assert before[0]["restaurant_id"] == 1
    assert before[0]["revenue"] == Decimal("50.00")
    assert after[0]["restaurant_id"] == 2
    assert after[0]["revenue"] == Decimal("60.00")

def test_revenue_report_endpoint(client, mock_orders, admin_access):
    response = client.get("/reports/revenue-by-restaurant")

    assert response.status_code == 200

    data = response.json()["revenue_by_restaurant"]

    assert len(data) == 2
    assert data[0]["restaurant_id"] == 1
    assert Decimal(str(data[0]["revenue"])) == Decimal("50.00")

def test_most_ordered_items_endpoint(client, mock_orders, admin_access):
    response = client.get("/reports/most-ordered-items")

    assert response.status_code == 200

    data = response.json()["most_ordered_items"]

    assert len(data) == 2
    assert data[0]["name"] == "Sushi"
    assert data[0]["quantity_ordered"] == 6

def test_order_status_report_endpoint(client, mock_orders, admin_access):
    response = client.get("/reports/orders-by-status")

    assert response.status_code == 200

    assert response.json()["order_counts"] == {
        "delivered": 3,
        "cancelled": 1,
        "pending": 1
    }

def test_owner_revenue_only_own_restaurant(mock_orders, restaurant_owner):
    result = reporting_services.get_revenue_by_restaurant(restaurant_owner)

    assert len(result) == 1
    assert result[0]["restaurant_id"] == 1
    assert result[0]["revenue"] == Decimal("50.00")

def test_owner_items_only_own_restaurant(mock_orders, restaurant_owner):
    result = reporting_services.get_most_ordered_items(restaurant_owner)

    assert len(result) == 1
    assert result[0]["restaurant_id"] == 1
    assert result[0]["quantity_ordered"] == 5

def test_owner_status_counts_only_own_restaurant(mock_orders,restaurant_owner):
    result = reporting_services.get_order_counts_by_status(restaurant_owner)

    assert result == {"delivered": 2, "cancelled": 1}
"""API contract tests for order retrieval and status changes."""

import json

import pytest

from app.dependencies.dependencies import get_current_user
from app.main import app
from app.repositories import order_repository
from app.schemas.customer import Address, Customer


@pytest.fixture
def sample_customer():
    return Customer(
        customerId=600,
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
def sample_orders():
    return [
        {
            "orderId": 1,
            "customerId": 600,
            "restaurant_id": 1,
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
def client(client, monkeypatch, data_files, sample_customer, sample_orders):
    data_files["orders"].write_text(json.dumps(sample_orders))
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: sample_customer)
    return client


def test_retrieving_unknown_order_returns_404(client):
    response = client.get("/orders/999999")

    assert response.status_code == 404


def test_updating_order_status(client):
    response = client.patch("/orders/1/status?new_status=confirmed")

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"


def test_cancelling_pending_order(client):
    response = client.patch("/orders/1/status?new_status=cancelled")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["orderId"] == 1


def test_cancelling_preparing_order_returns_409(client):
    client.patch("/orders/1/status?new_status=confirmed")
    client.patch("/orders/1/status?new_status=preparing")

    response = client.patch("/orders/1/status?new_status=cancelled")

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot transition order from 'preparing' to 'cancelled'"


def test_invalid_order_status_transition_returns_409(client):
    client.patch("/orders/1/status?new_status=confirmed")

    response = client.patch("/orders/1/status?new_status=delivered")

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot transition order from 'confirmed' to 'delivered'"


def test_updating_unknown_order_status_returns_404(client):
    response = client.patch("/orders/999999/status?new_status=confirmed")

    assert response.status_code == 404
    assert response.json()["detail"] == "Order 999999 not found"


def test_cancelled_order_remains_retrievable(client):
    client.patch("/orders/1/status?new_status=cancelled")

    response = client.get("/orders/1")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["orderId"] == 1
    assert response.json()["customerId"] == 600


def test_delivered_order_remains_retrievable(client, data_files, sample_orders):
    sample_orders[0]["status"] = "delivered"
    data_files["orders"].write_text(json.dumps(sample_orders))

    response = client.get("/orders/1")

    assert response.status_code == 200
    assert response.json()["status"] == "delivered"
    assert response.json()["orderId"] == 1
    assert response.json()["customerId"] == 600


def test_order_status_persistence_failure_preserves_original_file(client, data_files, monkeypatch):
    original = data_files["orders"].read_text()

    def fail_order_save(orders):
        raise OSError("simulated persistence failure")

    monkeypatch.setattr(order_repository, "write_orders_file", fail_order_save)

    response = client.patch("/orders/1/status?new_status=confirmed")

    assert response.status_code == 500
    assert response.json()["detail"] == "Unable to save the order update."
    assert data_files["orders"].read_text() == original

import json

import pytest

from app.repositories import order_repository
from auth_support import CASEY_ID


@pytest.fixture
def client(auth_client, isolated_users, tmp_path, monkeypatch):
    users = json.loads(isolated_users.read_text())
    customer = next(user for user in users if user["userId"] == CASEY_ID)
    order = {
        "orderId": 1,
        "customerId": CASEY_ID,
        "restaurant_id": 101,
        "restaurant_name": "Test Bistro",
        "deliveryAddress": customer["deliveryAddress"],
        "items": [],
        "subtotal": 10.0,
        "total": 10.0,
        "status": "pending",
        "created_at": "2026-11-26T00:00:00+00:00",
    }
    orders_file = tmp_path / "orders.json"
    orders_file.write_text(json.dumps([order]))
    for name in ("read_orders_file", "write_orders_file", "get_order"):
        monkeypatch.setattr(getattr(order_repository, name), "__defaults__", (orders_file,))
    return auth_client


def test_delivery_lifecycle(client, customer_headers, admin_headers):
    delivery = "/orders/1/delivery"

    assert client.get(delivery, headers=customer_headers).status_code == 404
    assert client.post(delivery, headers=admin_headers).status_code == 409

    for status in ("confirmed", "preparing", "ready"):
        assert client.patch(f"/orders/1/status?new_status={status}", headers=admin_headers).status_code == 200

    assert client.patch("/orders/1/status?new_status=out_for_delivery", headers=admin_headers).status_code == 409
    assert client.post(delivery, headers=admin_headers).status_code == 201
    assert client.post(delivery, headers=admin_headers).status_code == 409
    assert client.post(f"{delivery}/complete", headers=admin_headers).status_code == 409

    progress = {"status": "out_for_delivery"}

    assert client.patch(f"{delivery}/status", json=progress, headers=admin_headers).status_code == 409
    assert client.patch(f"{delivery}/driver", json={"driver_id": 0}, headers=admin_headers).status_code == 422
    assert client.patch(f"{delivery}/driver", json={"driver_id": 12}, headers=admin_headers).json()["status"] == "assigned"
    assert client.patch(f"{delivery}/status", json=progress, headers=admin_headers).json()["status"] == "out_for_delivery"
    assert client.get("/orders/1", headers=customer_headers).json()["status"] == "out_for_delivery"
    assert client.patch("/orders/1/status?new_status=delivered", headers=admin_headers).status_code == 409
    assert client.patch(f"{delivery}/driver", json={"driver_id": 13}, headers=admin_headers).status_code == 409
    assert client.post(f"{delivery}/complete", headers=admin_headers).json()["status"] == "delivered"
    assert client.post(f"{delivery}/complete", headers=admin_headers).status_code == 200
    assert client.get(delivery, headers=customer_headers).json() == {"order_id": 1, "driver_id": 12, "status": "delivered"}

    response = client.get("/orders/1", headers=customer_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "delivered"
    assert response.json()["orderId"] == 1
    assert response.json()["customerId"] == CASEY_ID

def test_restaurant_owner_cannot_manage_another_restaurants_delivery(
    client, manager_headers, tmp_path
):
    client.headers.update(manager_headers)

    orders_file = tmp_path / "orders.json"
    orders = json.loads(orders_file.read_text())
    orders[0]["restaurant_id"] = 102
    orders_file.write_text(json.dumps(orders))


def test_restaurant_owner_cannot_manage_another_restaurants_delivery(
    client, manager_headers, tmp_path
):
    orders_file = tmp_path / "orders.json"
    orders = json.loads(orders_file.read_text())
    orders[0]["restaurant_id"] = 102
    orders_file.write_text(json.dumps(orders))

    path = "/orders/1/delivery"

    assert client.get(path, headers=manager_headers).status_code == 403
    assert client.post(path, headers=manager_headers).status_code == 403
    assert client.patch(f"{path}/driver", json={"driver_id": 12}, headers=manager_headers).status_code == 403
    assert client.patch(f"{path}/status", json={"status": "out_for_delivery"}, headers=manager_headers).status_code == 403
    assert client.post(f"{path}/complete", headers=manager_headers).status_code == 403


def test_delivery_routes_hide_other_customers_orders(client, other_customer_headers):
    path = "/orders/1/delivery"

    assert client.get(path, headers=other_customer_headers).status_code == 403
    assert client.post(path, headers=other_customer_headers).status_code == 403
    assert client.patch(f"{path}/driver", json={"driver_id": 12}, headers=other_customer_headers).status_code == 403
    assert client.patch(f"{path}/status", json={"status": "out_for_delivery"}, headers=other_customer_headers).status_code == 403
    assert client.post(f"{path}/complete", headers=other_customer_headers).status_code == 403


def test_delivery_routes_require_authentication(auth_client):
    assert auth_client.get("/deliveries").status_code == 401
    path = "/orders/1/delivery"

    assert auth_client.get(path).status_code == 401
    assert auth_client.post(path).status_code == 401
    assert auth_client.patch(f"{path}/driver", json={"driver_id": 12}).status_code == 401
    assert auth_client.patch(f"{path}/status", json={"status": "out_for_delivery"}).status_code == 401
    assert auth_client.post(f"{path}/complete").status_code == 401


def test_delivery_creation_failure_preserves_order_file(client, admin_headers, tmp_path, monkeypatch):
    for status in ("confirmed", "preparing", "ready"):
        response = client.patch(f"/orders/1/status?new_status={status}", headers=admin_headers)
        assert response.status_code == 200

    orders_file = tmp_path / "orders.json"
    original_orders = json.loads(orders_file.read_text())

    def fail_order_save(orders):
        raise OSError("simulated persistence failure")

    monkeypatch.setattr(order_repository, "write_orders_file", fail_order_save)

    response = client.post("/orders/1/delivery", headers=admin_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Unable to access delivery data."
    assert json.loads(orders_file.read_text()) == original_orders
    assert "delivery" not in json.loads(orders_file.read_text())[0]
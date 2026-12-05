import json

import pytest

from app.repositories import order_repository
from auth_support import CASEY_ID


@pytest.fixture
def client(auth_client, isolated_users, tmp_path, monkeypatch):
    customers = json.loads(isolated_users.read_text())
    customer = next(customer for customer in customers if customer["customerId"] == CASEY_ID)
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


def test_delivery_lifecycle(client, customer_headers, manager_headers):
    client.headers.update(customer_headers)
    delivery = "/orders/1/delivery"
    assert client.get(delivery, headers=manager_headers).status_code == 404
    assert client.post(delivery, headers=manager_headers).status_code == 409
    for status in ("confirmed", "preparing", "ready"):
        assert client.patch(f"/orders/1/status?new_status={status}").status_code == 200
    assert client.patch("/orders/1/status?new_status=out_for_delivery").status_code == 409
    assert client.post(delivery, headers=manager_headers).status_code == 201
    assert client.post(delivery, headers=manager_headers).status_code == 409
    assert client.post(f"{delivery}/complete", headers=manager_headers).status_code == 409
    progress = {"status": "out_for_delivery"}
    assert client.patch(f"{delivery}/status", headers=manager_headers, json=progress).status_code == 409
    assert client.patch(f"{delivery}/driver", headers=manager_headers, json={"driver_id": 0}).status_code == 422
    assert client.patch(f"{delivery}/driver", headers=manager_headers, json={"driver_id": 12}).json()["status"] == "assigned"
    assert client.patch(f"{delivery}/status", headers=manager_headers, json=progress).json()["status"] == "out_for_delivery"
    assert client.get("/orders/1").json()["status"] == "out_for_delivery"
    assert client.patch("/orders/1/status?new_status=delivered").status_code == 409
    assert client.patch(f"{delivery}/driver", headers=manager_headers, json={"driver_id": 13}).status_code == 409
    assert client.post(f"{delivery}/complete", headers=manager_headers).json()["status"] == "delivered"
    assert client.post(f"{delivery}/complete", headers=manager_headers).status_code == 200
    assert client.get(delivery).json() == {"order_id": 1, "driver_id": 12, "status": "delivered"}

    response = client.get("/orders/1")

    assert response.status_code == 200
    assert response.json()["status"] == "delivered"
    assert response.json()["orderId"] == 1
    assert response.json()["customerId"] == CASEY_ID


def test_customer_cannot_manage_deliveries(client, customer_headers, manager_headers):
    path = "/orders/1/delivery"
    for status in ("confirmed", "preparing", "ready"):
        assert client.patch(f"/orders/1/status?new_status={status}", headers=customer_headers).status_code == 200
    assert client.post(path, headers=manager_headers).status_code == 201
    headers = {**customer_headers, "X-Role": "manager"}
    assert client.get("/deliveries", headers=headers).status_code == 403
    assert client.get(path, headers=headers).json()["status"] == "pending"
    assert client.patch("/customers/9001", headers=headers, json={"role": "manager"}).status_code == 200
    assert client.get("/auth/me", headers=headers).json()["role"] == "customer"
    assert client.post(path, headers=headers).status_code == 403
    assert client.patch(f"{path}/driver", headers=headers, json={"driver_id": 12}).status_code == 403
    assert client.patch(f"{path}/status", headers=headers, json={"status": "out_for_delivery"}).status_code == 403
    assert client.post(f"{path}/complete", headers=headers).status_code == 403
    assert client.get("/deliveries", headers=manager_headers).json() == [
        {"orderId": 1, "restaurant_name": "Test Bistro", "status": "ready"}
    ]


def test_delivery_routes_require_authentication(auth_client):
    assert auth_client.get("/deliveries").status_code == 401
    path = "/orders/1/delivery"
    assert auth_client.get(path).status_code == 401
    assert auth_client.post(path).status_code == 401
    assert auth_client.patch(f"{path}/driver", json={"driver_id": 12}).status_code == 401
    assert auth_client.patch(f"{path}/status", json={"status": "out_for_delivery"}).status_code == 401
    assert auth_client.post(f"{path}/complete").status_code == 401


def test_delivery_creation_failure_preserves_order_file(client, customer_headers, manager_headers, tmp_path, monkeypatch):
    client.headers.update(customer_headers)

    for status in ("confirmed", "preparing", "ready"):
        response = client.patch(f"/orders/1/status?new_status={status}")
        assert response.status_code == 200

    orders_file = tmp_path / "orders.json"
    original_orders = json.loads(orders_file.read_text())

    def fail_order_save(orders):
        raise OSError("simulated persistence failure")

    monkeypatch.setattr(order_repository, "write_orders_file", fail_order_save)

    response = client.post("/orders/1/delivery", headers=manager_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Unable to save the delivery update."
    assert json.loads(orders_file.read_text()) == original_orders
    assert "delivery" not in json.loads(orders_file.read_text())[0]

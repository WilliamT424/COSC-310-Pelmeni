"""End-to-end checkout through the HTTP API against temporary data files (nothing in data/ is touched)."""
import json

import pytest

from auth_support import CASEY_ID
import app.repositories.cart_repository as cart_repository
import app.repositories.order_repository as order_repository

RESTAURANT_ID = 101
CHECKOUT = f"/customers/{CASEY_ID}/checkout?restaurant_id={RESTAURANT_ID}"
CART = f"/customers/{CASEY_ID}/cart?restaurant_id={RESTAURANT_ID}"


@pytest.fixture
def data_files(tmp_path, monkeypatch):
    carts, orders = tmp_path / "carts.json", tmp_path / "orders.json"
    carts.write_text("[]")
    orders.write_text("[]")
    monkeypatch.setattr(cart_repository, "CARTS_FILE", carts)
    for func in ("read_orders_file", "write_orders_file", "get_order", "get_orders_by_customer"):
        monkeypatch.setattr(getattr(order_repository, func), "__defaults__", (orders,))
    return carts, orders


@pytest.fixture
def casey(auth_client, customer_headers, data_files):
    """Casey with 2 x Test Burger (menu 1, item 1) in the cart."""
    response = auth_client.post(
        f"/customers/{CASEY_ID}/cart/items", headers=customer_headers,
        json={"restaurant_id": RESTAURANT_ID, "menu_id": 1, "menu_item_id": 1, "quantity": 2},
    )
    assert response.status_code == 200
    return auth_client


def test_checkout_persists_order_clears_cart_and_is_retrievable(casey, customer_headers, data_files):
    carts_file, orders_file = data_files
    response = casey.post(CHECKOUT, headers=customer_headers)

    assert response.status_code == 201
    order = response.json()
    assert order["total"] == order["subtotal"] == 19.98
    assert order["restaurant_name"] == "Test Bistro"
    assert order["status"] == "pending"

    assert json.loads(orders_file.read_text()) == [order]
    assert json.loads(carts_file.read_text())[0]["items"] == []
    assert casey.get(f"/orders/{order['orderId']}", headers=customer_headers).json() == order
    assert casey.get(f"/customers/{CASEY_ID}/orders", headers=customer_headers).json() == {"orders": [order]}


def test_order_is_a_snapshot_unaffected_by_later_menu_changes(casey, customer_headers, manager_headers):
    order = casey.post(CHECKOUT, headers=customer_headers).json()
    response = casey.patch("/restaurants/101/menus/1/items/1", headers=manager_headers, json={"price": 50, "name": "Renamed"})
    assert response.status_code == 200

    assert casey.get(f"/orders/{order['orderId']}", headers=customer_headers).json() == order


def test_checkout_uses_menu_price_not_stale_cart_price(casey, customer_headers, manager_headers):
    response = casey.patch("/restaurants/101/menus/1/items/1", headers=manager_headers, json={"price": 20})
    assert response.status_code == 200
    order = casey.post(CHECKOUT, headers=customer_headers).json()

    assert order["items"][0]["price"] == 20
    assert order["total"] == 40


def test_failed_checkout_keeps_cart_and_saves_nothing(casey, customer_headers, manager_headers, data_files):
    carts_file, orders_file = data_files
    updated = casey.patch("/restaurants/101/menus/1/items/1", headers=manager_headers, json={"available": False})
    assert updated.status_code == 200

    response = casey.post(CHECKOUT, headers=customer_headers)

    assert response.status_code == 409
    assert json.loads(orders_file.read_text()) == []
    assert len(json.loads(carts_file.read_text())[0]["items"]) == 1


def test_second_checkout_of_same_cart_is_refused(casey, customer_headers, data_files):
    assert casey.post(CHECKOUT, headers=customer_headers).status_code == 201
    assert casey.post(CHECKOUT, headers=customer_headers).status_code == 409
    assert len(json.loads(data_files[1].read_text())) == 1


def test_checkout_requires_authentication_and_ownership(casey, customer_headers, other_customer_headers, manager_headers):
    assert casey.post(CHECKOUT).status_code == 401
    assert casey.post(CHECKOUT, headers=other_customer_headers).status_code == 403
    assert casey.post(CHECKOUT, headers=manager_headers).status_code == 403


def test_get_order_requires_authentication_and_ownership(casey, customer_headers, other_customer_headers, manager_headers):
    order = casey.post(CHECKOUT, headers=customer_headers).json()
    path = f"/orders/{order['orderId']}"

    assert casey.get(path).status_code == 401
    assert casey.get(path, headers=other_customer_headers).status_code == 403
    assert casey.get(path, headers=manager_headers).status_code == 200
    assert casey.get("/orders/999999", headers=customer_headers).status_code == 404


def test_checkout_persistence_failure_returns_500_and_preserves_cart(casey, customer_headers, data_files, monkeypatch):
    carts_file, orders_file = data_files

    def fail_order_save(orders):
        raise OSError("simulated persistence failure")

    monkeypatch.setattr("app.services.checkout_services.write_orders_file", fail_order_save)

    response = casey.post(CHECKOUT, headers=customer_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Unable to complete checkout. Your cart has not been cleared."
    assert json.loads(orders_file.read_text()) == []
    assert len(json.loads(carts_file.read_text())[0]["items"]) == 1
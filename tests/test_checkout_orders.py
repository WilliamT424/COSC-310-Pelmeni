from datetime import datetime
from threading import Thread
from types import SimpleNamespace
import pytest
from app.repositories import order_repository
from app.services.checkout_services import CartNotFound, CustomerNotFound, InvalidCart, checkout


def assert_no_side_effects(state):
    assert state["saved"] == []
    assert state["cleared"] == []


def test_checkout_creates_pending_order_with_current_prices(checkout_state):
    order = checkout(7, 101)

    assert order["orderId"] == 1
    assert order["customerId"] == 7
    assert order["restaurant_id"] == 101
    assert order["restaurant_name"] == "Test Bistro"
    assert order["deliveryAddress"] == checkout_state["customer"].deliveryAddress
    assert order["status"] == "pending"
    assert order["items"] == [
        {
            "menu_item_id": 5,
            "menu_id": 3, "name": "Fresh Pizza",
            "price": 12.50,
            "quantity": 2,
        }
    ]
    assert order["subtotal"] == 25.00
    assert order["total"] == 25.00
    assert datetime.fromisoformat(order["created_at"]).utcoffset().total_seconds() == 0
    assert checkout_state["orders"] == [order]
    assert checkout_state["cleared"] == [(7, 101)]


def test_checkout_uses_next_order_id(checkout_state):
    checkout_state["orders"] = [{"orderId": 4}, {"orderId": 9}]
    order = checkout(7, 101)
    assert order["orderId"] == 10
    assert len(checkout_state["orders"]) == 3


@pytest.mark.parametrize("customer", [None, SimpleNamespace(userId=7, customerId=7, role="customer", status=False)])
def test_checkout_rejects_missing_or_inactive_customer(checkout_state, customer):
    checkout_state["customer"] = customer
    with pytest.raises(CustomerNotFound):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_rejects_missing_cart(checkout_state):
    checkout_state["cart"] = None
    with pytest.raises(CartNotFound):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_rejects_missing_restaurant(checkout_state):
    checkout_state["restaurant"] = None
    with pytest.raises(InvalidCart, match="no longer exists"):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_rejects_empty_cart(checkout_state):
    checkout_state["cart"]["items"] = []
    with pytest.raises(InvalidCart, match="Cart is empty"):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


@pytest.mark.parametrize("quantity", [0, -1, 1.5, True, "2"])
def test_checkout_rejects_bad_quantities(checkout_state, quantity):
    checkout_state["cart"]["items"][0]["quantity"] = quantity
    with pytest.raises(InvalidCart, match="Invalid quantity"):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_rejects_missing_menu_item(checkout_state):
    checkout_state["menu_items"] = []
    with pytest.raises(InvalidCart, match="not found"):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_rejects_unavailable_menu_item(checkout_state):
    checkout_state["menu_items"][0]["available"] = False
    with pytest.raises(InvalidCart, match="not available"):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_does_not_clear_cart_if_save_fails(checkout_state, monkeypatch):
    def failing_write(orders):
        raise OSError("simulated save failure")

    monkeypatch.setattr("app.repositories.order_repository.write_orders_file", failing_write)
    with pytest.raises(OSError, match="simulated save failure"):
        checkout(7, 101)
    assert checkout_state["cleared"] == []
    assert checkout_state["orders"] == []


def test_reprice_items_validates_all_cart_lines(checkout_state):
    checkout_state["cart"]["items"].append(
        {"menu_id": 3, "menu_item_id": 99, "price": 1, "quantity": 1}
    )
    with pytest.raises(InvalidCart, match="99 not found"):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_rejects_quantity_over_maximum(checkout_state):
    checkout_state["cart"]["items"][0]["quantity"] = 100
    with pytest.raises(InvalidCart, match="exceeds the maximum"):
        checkout(7, 101)
    assert_no_side_effects(checkout_state)


def test_checkout_still_returns_saved_order_if_clearing_cart_fails(checkout_state, monkeypatch):
    def failing_clear(customer_id, restaurant_id):
        raise OSError("simulated clear failure")

    monkeypatch.setattr("app.services.cart_services.clear_cart", failing_clear)
    order = checkout(7, 101)
    assert checkout_state["orders"] == [order]


def test_checkout_holds_order_lock_while_reading_and_writing(checkout_state, monkeypatch):
    held = []

    def other_thread_is_blocked():
        acquired = []

        def attempt():
            if order_repository._store.lock.acquire(blocking=False):
                order_repository._store.lock.release()
                acquired.append(True)

        thread = Thread(target=attempt)
        thread.start()
        thread.join()
        return not acquired

    def read_orders(file_path=None):
        held.append(other_thread_is_blocked())
        return []

    monkeypatch.setattr("app.repositories.order_repository.read_orders_file", read_orders)
    monkeypatch.setattr(
        "app.repositories.order_repository.write_orders_file",
        lambda orders, file_path=None: held.append(other_thread_is_blocked()),
    )

    checkout(7, 101)

    assert held == [True, True]

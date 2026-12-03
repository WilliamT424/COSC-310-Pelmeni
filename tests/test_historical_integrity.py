import pytest
from copy import deepcopy
from app.services.checkout_services import checkout
from app.services.order_services import retrieve_order
from app.repositories import order_repository
from test_checkout_orders import checkout_state

@pytest.fixture
def historical_state(checkout_state, monkeypatch):
    monkeypatch.setattr(
        order_repository,
        "read_orders_file",
        lambda file_path=None: deepcopy(checkout_state["orders"])
    )

    return checkout_state

def test_menu_price_change_preserves_order(historical_state):
    order = checkout(7, 101)
    historical_state["menu_items"][0]["price"] = 20.00
    saved_order = retrieve_order(order["orderId"])

    assert saved_order["items"][0]["price"] == 12.50
    assert saved_order["subtotal"] == 25.00
    assert saved_order["total"] == 25.00
    assert saved_order == order

def test_new_order_uses_updated_price(historical_state):
    first_order = checkout(7, 101)
    historical_state["menu_items"][0]["price"] = 20.00
    second_order = checkout(7, 101)
    saved_first_order = retrieve_order(first_order["orderId"])
    saved_second_order = retrieve_order(second_order["orderId"])

    assert saved_first_order["items"][0]["price"] == 12.50
    assert saved_first_order["total"] == 25.00
    assert saved_second_order["items"][0]["price"] == 20.00
    assert saved_second_order["total"] == 40.00

def test_address_change_preserves_order(historical_state):
    order = checkout(7, 101)
    original_address = deepcopy(order["deliveryAddress"])
    historical_state["customer"].deliveryAddress["street"] = ("456 New Street")
    saved_order = retrieve_order(order["orderId"])

    assert saved_order["deliveryAddress"] == original_address
    assert saved_order["deliveryAddress"]["street"] == "123 Test Street"

def test_new_order_uses_updated_address(historical_state):
    first_order = checkout(7, 101)
    historical_state["customer"].deliveryAddress["street"] = ("456 New Street")
    second_order = checkout(7, 101)
    saved_first_order = retrieve_order(first_order["orderId"])
    saved_second_order = retrieve_order(second_order["orderId"])

    assert saved_first_order["deliveryAddress"]["street"] == ("123 Test Street")
    assert saved_second_order["deliveryAddress"]["street"] == ("456 New Street")

def test_restaurant_rename_preserves_order(historical_state):
    order = checkout(7, 101)
    historical_state["restaurant"]["name"] = "New Bistro"
    saved_order = retrieve_order(order["orderId"])

    assert saved_order["restaurant_name"] == "Test Bistro"
    assert saved_order["restaurant_id"] == 101

def test_menu_item_rename_preserves_order(historical_state):
    order = checkout(7, 101)
    historical_state["menu_items"][0]["name"] = "Special Pizza"
    saved_order = retrieve_order(order["orderId"])

    assert saved_order["items"][0]["name"] == "Fresh Pizza"
    assert saved_order["items"][0]["menu_item_id"] == 5

def test_unavailable_menu_item_preserves_order(historical_state):
    order = checkout(7, 101)
    historical_state["menu_items"][0]["available"] = False
    saved_order = retrieve_order(order["orderId"])

    assert saved_order is not None
    assert saved_order["items"][0]["name"] == "Fresh Pizza"
    assert saved_order["items"][0]["quantity"] == 2
    assert saved_order["total"] == 25.00

def test_removed_menu_item_preserves_order(historical_state):
    order = checkout(7, 101)
    historical_state["menu_items"].clear()
    saved_order = retrieve_order(order["orderId"])

    assert saved_order is not None
    assert len(saved_order["items"]) == 1
    assert saved_order["items"][0]["name"] == "Fresh Pizza"
    assert saved_order["items"][0]["price"] == 12.50
    assert saved_order["total"] == 25.00

def test_deactivated_customer_preserves_order(historical_state):
    order = checkout(7, 101)
    historical_state["customer"].status = False
    saved_order = retrieve_order(order["orderId"])

    assert saved_order is not None
    assert saved_order["customerId"] == 7
    assert saved_order["deliveryAddress"] == order["deliveryAddress"]
    assert saved_order["total"] == 25.00

def test_removed_restaurant_preserves_order(historical_state):
    order = checkout(7, 101)
    historical_state["restaurant"] = None
    saved_order = retrieve_order(order["orderId"])

    assert saved_order is not None
    assert saved_order["restaurant_id"] == 101
    assert saved_order["restaurant_name"] == "Test Bistro"
    assert saved_order["total"] == 25.00



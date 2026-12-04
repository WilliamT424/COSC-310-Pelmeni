"""Exercise workflows across the API and isolated JSON repositories."""

from decimal import Decimal

import pytest

from auth_support import CASEY_ID, CUSTOMER_PATH
from test_critical_workflows import (
    BURGER,
    CART,
    CART_QUERY,
    CHECKOUT,
    FRIES,
    RESTAURANT_ID,
    add_to_cart,
    api,
    assert_checkout_refused,
    data_files,
    edit_item,
    make_ready,
    place_order,
    read,
    set_status,
)


def test_reports_reflect_orders_made_through_the_real_workflow(api):
    delivered = place_order(api, quantity=2)
    cart = api.get(f"{CART}{CART_QUERY}")
    assert cart.status_code == 200
    assert cart.json()["items"] == []

    cancelled = place_order(api, quantity=7)
    assert set_status(api, cancelled["orderId"], "cancelled").status_code == 200
    make_ready(api, delivered["orderId"])
    path = f"/orders/{delivered['orderId']}/delivery"
    assert api.post(path).status_code == 201
    assert api.patch(f"{path}/driver", json={"driver_id": 12}).status_code == 200
    assert api.patch(f"{path}/status", json={"status": "out_for_delivery"}).status_code == 200
    assert api.get("/reports/revenue-by-restaurant").json()["revenue_by_restaurant"] == []

    assert api.post(f"{path}/complete").status_code == 200

    saved_order = api.get(f"/orders/{delivered['orderId']}")
    assert saved_order.status_code == 200
    assert saved_order.json()["status"] == "delivered"
    assert saved_order.json()["items"] == delivered["items"]
    response = api.get("/reports/revenue-by-restaurant")
    assert response.status_code == 200
    revenue = response.json()["revenue_by_restaurant"]
    assert [(row["restaurant_id"], Decimal(row["revenue"])) for row in revenue] == [
        (RESTAURANT_ID, Decimal("19.98")),
    ]
    items = api.get("/reports/most-ordered-items").json()["most_ordered_items"]
    assert items[0]["quantity_ordered"] == 2
    assert api.get("/reports/orders-by-status").json()["order_counts"] == {"cancelled": 1, "delivered": 1}


def test_one_unavailable_item_blocks_the_whole_order(api, data_files):
    edit_item(api, FRIES, available=True)
    assert add_to_cart(api, BURGER).status_code == 200
    assert add_to_cart(api, FRIES).status_code == 200
    edit_item(api, FRIES, available=False)

    assert assert_checkout_refused(api, data_files) == "Menu item 'Test Fries' is not available"
    history = api.get(f"/customers/{CASEY_ID}/orders")
    assert history.status_code == 200
    assert history.json()["orders"] == []


@pytest.mark.parametrize("new_price, expected_total", [(12.5, 25.0), (5.0, 10.0)])
def test_checkout_recalculates_after_a_price_change(api, new_price, expected_total):
    cart = add_to_cart(api, quantity=2)
    assert cart.status_code == 200
    assert cart.json()["total"] == 19.98
    edit_item(api, BURGER, price=new_price)

    response = api.post(CHECKOUT)

    assert response.status_code == 201
    order = response.json()
    assert order["items"][0]["price"] == new_price
    assert order["subtotal"] == order["total"] == expected_total


def test_customer_address_update_applies_only_to_future_orders(api):
    first_order = place_order(api)
    original_address = first_order["deliveryAddress"]
    assert original_address["street"] == "1 Test Street"

    updated_address = {**original_address, "street": "456 New Street", "postal_code": "V1Y 2A1"}
    update = api.patch(
        CUSTOMER_PATH.format(customer_id=CASEY_ID),
        json={"street": updated_address["street"], "postal_code": updated_address["postal_code"]},
    )
    assert update.status_code == 200
    assert update.json()["deliveryAddress"] == updated_address
    second_order = place_order(api)
    assert second_order["orderId"] != first_order["orderId"]
    assert second_order["deliveryAddress"] == updated_address

    history = api.get(f"/customers/{CASEY_ID}/orders")
    assert history.status_code == 200
    assert {
        order["orderId"]: order["deliveryAddress"] for order in history.json()["orders"]
    } == {
        first_order["orderId"]: original_address,
        second_order["orderId"]: updated_address,
    }


def test_cancelled_order_cannot_resume_fulfillment(api, data_files):
    order_id = place_order(api)["orderId"]
    assert set_status(api, order_id, "confirmed").status_code == 200
    assert set_status(api, order_id, "cancelled").status_code == 200
    before = read(data_files["orders"])
    assert before[0]["status"] == "cancelled"

    assert set_status(api, order_id, "preparing").status_code == 409
    assert read(data_files["orders"]) == before
    order = api.get(f"/orders/{order_id}")
    assert order.status_code == 200
    assert order.json()["status"] == "cancelled"


def test_checkout_can_be_retried_after_a_save_failure(api, data_files, monkeypatch):
    assert add_to_cart(api, quantity=2).status_code == 200

    def fail_save(orders):
        raise OSError("simulated persistence failure")

    with monkeypatch.context() as patch:
        patch.setattr("app.services.checkout_services.write_orders_file", fail_save)
        assert_checkout_refused(api, data_files, status_code=500)

    retry = api.post(CHECKOUT)
    assert retry.status_code == 201
    assert retry.json()["items"][0]["quantity"] == 2
    assert read(data_files["orders"]) == [retry.json()]

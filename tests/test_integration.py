"""Exercise workflows across the API and isolated JSON repositories."""

from decimal import Decimal

import pytest

from app.repositories.menu_repositories import write_menus_file
from auth_support import CASEY_ID, USER_PATH, PASSWORD, bearer, login, token_for
from test_critical_workflows import (  # noqa: F401 (admin_api is a pytest fixture)
    BURGER,
    CART,
    CART_QUERY,
    CHECKOUT,
    FRIES,
    RESTAURANT_ID,
    add_to_cart,
    admin_api,
    assert_checkout_refused,
    edit_item,
    make_ready,
    place_order,
    read,
    set_status,
)


def test_reports_reflect_orders_made_through_the_real_workflow(api, admin_api):  # noqa: F811
    delivered = place_order(api, quantity=2)
    cart = api.get(f"{CART}{CART_QUERY}")
    assert cart.status_code == 200
    assert cart.json()["items"] == []

    cancelled = place_order(api, quantity=7)
    assert set_status(api, cancelled["orderId"], "cancelled").status_code == 200
    make_ready(admin_api, delivered["orderId"])
    path = f"/orders/{delivered['orderId']}/delivery"
    assert admin_api.post(path).status_code == 201
    assert admin_api.patch(f"{path}/driver", json={"driver_id": 12}).status_code == 200
    assert admin_api.patch(f"{path}/status", json={"status": "out_for_delivery"}).status_code == 200
    assert admin_api.get("/reports/revenue-by-restaurant").json()["revenue_by_restaurant"] == []

    assert admin_api.post(f"{path}/complete").status_code == 200

    saved_order = api.get(f"/orders/{delivered['orderId']}")
    assert saved_order.status_code == 200
    assert saved_order.json()["status"] == "delivered"
    assert saved_order.json()["items"] == delivered["items"]
    response = admin_api.get("/reports/revenue-by-restaurant")
    assert response.status_code == 200
    revenue = response.json()["revenue_by_restaurant"]
    assert [(row["restaurant_id"], Decimal(row["revenue"])) for row in revenue] == [
        (RESTAURANT_ID, Decimal("19.98")),
    ]
    items = admin_api.get("/reports/most-ordered-items").json()["most_ordered_items"]
    assert items[0]["quantity_ordered"] == 2
    assert admin_api.get("/reports/orders-by-status").json()["order_counts"] == {"cancelled": 1, "delivered": 1}


def test_one_unavailable_item_blocks_the_whole_order(api, admin_api, data_files):  # noqa: F811
    edit_item(admin_api, FRIES, available=True)
    assert add_to_cart(api, BURGER).status_code == 200
    assert add_to_cart(api, FRIES).status_code == 200
    edit_item(admin_api, FRIES, available=False)

    assert assert_checkout_refused(api, data_files) == "Menu item 'Test Fries' is not available"
    history = api.get(f"/customers/{CASEY_ID}/orders")
    assert history.status_code == 200
    assert history.json()["orders"] == []


@pytest.mark.parametrize("new_price, expected_total", [(12.5, 25.0), (5.0, 10.0)])
def test_checkout_recalculates_after_a_price_change(api, admin_api, new_price, expected_total):  # noqa: F811
    cart = add_to_cart(api, quantity=2)
    assert cart.status_code == 200
    assert cart.json()["total"] == 19.98
    edit_item(admin_api, BURGER, price=new_price)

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
        USER_PATH.format(user_id=CASEY_ID),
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


def test_cancelled_order_cannot_resume_fulfillment(api, admin_api, data_files):  # noqa: F811
    order_id = place_order(api)["orderId"]
    assert set_status(admin_api, order_id, "confirmed").status_code == 200
    assert set_status(api, order_id, "cancelled").status_code == 200
    before = read(data_files["orders"])
    assert before[0]["status"] == "cancelled"

    assert set_status(admin_api, order_id, "preparing").status_code == 409
    assert read(data_files["orders"]) == before
    order = api.get(f"/orders/{order_id}")
    assert order.status_code == 200
    assert order.json()["status"] == "cancelled"


def test_checkout_can_be_retried_after_a_save_failure(api, data_files, monkeypatch):
    assert add_to_cart(api, quantity=2).status_code == 200

    def fail_save(orders):
        raise OSError("simulated persistence failure")

    with monkeypatch.context() as patch:
        patch.setattr("app.repositories.order_repository.write_orders_file", fail_save)
        assert_checkout_refused(api, data_files, status_code=500)

    retry = api.post(CHECKOUT)
    assert retry.status_code == 201
    assert retry.json()["items"][0]["quantity"] == 2
    assert read(data_files["orders"]) == [retry.json()]


def test_checkout_only_clears_the_selected_restaurant_cart(api, data_files, sample_menus, tmp_path):
    second_restaurant = 102
    second_item = {"id": BURGER, "name": "Diner Burger", "price": 6.25, "available": True}
    second_menu = {
        "id": 1, "restaurant_id": second_restaurant, "name": "Diner Menu", "items": [second_item],
    }
    write_menus_file([*sample_menus, second_menu], file_path=tmp_path / "menus.json")

    assert add_to_cart(api, quantity=2).status_code == 200
    second_cart = api.post(f"{CART}/items", json={
        "restaurant_id": second_restaurant, "menu_id": 1, "menu_item_id": BURGER, "quantity": 3,
    })
    assert second_cart.status_code == 200
    assert second_cart.json()["total"] == 18.75

    first_order = api.post(CHECKOUT)
    assert first_order.status_code == 201
    assert first_order.json()["restaurant_id"] == RESTAURANT_ID
    assert first_order.json()["total"] == 19.98
    remaining_cart = api.get(CART, params={"restaurant_id": second_restaurant})
    assert remaining_cart.status_code == 200
    assert remaining_cart.json()["items"] == second_cart.json()["items"]

    second_order = api.post(f"/customers/{CASEY_ID}/checkout", params={"restaurant_id": second_restaurant})
    assert second_order.status_code == 201
    assert second_order.json()["restaurant_id"] == second_restaurant
    assert second_order.json()["items"] == second_cart.json()["items"]
    assert second_order.json()["total"] == 18.75
    assert read(data_files["orders"]) == [first_order.json(), second_order.json()]


def test_new_customer_can_order_then_loses_checkout_access_on_deactivation(auth_client, data_files):
    email = "new-customer@example.com"

    registration = auth_client.post("/users", json={
        "name": "New Customer",
        "email": email,
        "password": PASSWORD,
        "street": "23 Market Street",
        "city": "Kelowna",
        "province": "BC",
        "postal_code": "V1Y 2A1",
        "country": "Canada",
    })

    assert registration.status_code == 201
    customer = registration.json()

    account = USER_PATH.format(user_id=customer["userId"])
    customer_path = f"/customers/{customer['userId']}"

    headers = bearer(token_for(auth_client, email))
    checkout_params = {"restaurant_id": RESTAURANT_ID}

    cart_item = {
        **checkout_params,
        "menu_id": 1,
        "menu_item_id": BURGER,
        "quantity": 1,
    }

    assert auth_client.post(
        f"{customer_path}/cart/items",
        json=cart_item,
        headers=headers,
    ).status_code == 200

    order = auth_client.post(
        f"{customer_path}/checkout",
        params=checkout_params,
        headers=headers,
    )

    assert order.status_code == 201
    assert order.json()["customerId"] == customer["userId"]
    assert order.json()["deliveryAddress"] == customer["deliveryAddress"]

    assert auth_client.post(
        f"{customer_path}/cart/items",
        json=cart_item,
        headers=headers,
    ).status_code == 200

    carts_before = read(data_files["carts"])

    deactivation = auth_client.post(
        f"{account}/deactivate",
        headers=headers,
    )

    assert deactivation.status_code == 200
    assert deactivation.json()["status"] is False
    assert login(auth_client, email).status_code == 401

    rejected = auth_client.post(
        f"{customer_path}/checkout",
        params=checkout_params,
        headers=headers,
    )

    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "Account is inactive"
    assert read(data_files["carts"]) == carts_before
    assert read(data_files["orders"]) == [order.json()]

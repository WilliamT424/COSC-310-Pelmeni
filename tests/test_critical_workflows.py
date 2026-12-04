import json
from decimal import Decimal

import pytest

import app.repositories.cart_repository as cart_repository
import app.repositories.order_repository as order_repository
from app.services.order_services import ORDER_STATUS_TRANSITIONS
from auth_support import CASEY_ID

RESTAURANT_ID = 101
MENU_ITEMS = "/restaurants/101/menus/1/items"
CART = f"/customers/{CASEY_ID}/cart"
CART_QUERY = f"?restaurant_id={RESTAURANT_ID}"
CHECKOUT = f"/customers/{CASEY_ID}/checkout{CART_QUERY}"
BURGER, FRIES = 1, 2  # ids from the sample menu; the burger (9.99) is available, the fries (3.99) are not

ALL_STATUSES = list(ORDER_STATUS_TRANSITIONS)
# These two are only reachable through the delivery endpoints
DELIVERY_ONLY = {"out_for_delivery", "delivered"}


@pytest.fixture
def data_files(tmp_path, monkeypatch):
    carts, orders = tmp_path / "carts.json", tmp_path / "orders.json"
    carts.write_text("[]")
    orders.write_text("[]")
    monkeypatch.setattr(cart_repository, "CARTS_FILE", carts)
    for name in ("read_orders_file", "write_orders_file", "get_order", "get_orders_by_customer"):
        monkeypatch.setattr(getattr(order_repository, name), "__defaults__", (orders,))
    return {"carts": carts, "orders": orders}


@pytest.fixture
def api(auth_client, customer_headers, data_files):
    """A client signed in as Casey, with empty carts and orders."""
    auth_client.headers.update(customer_headers)
    return auth_client


def read(path):
    return json.loads(path.read_text())


def add_to_cart(api, item_id=BURGER, quantity=1):
    return api.post(f"{CART}/items", json={
        "restaurant_id": RESTAURANT_ID, "menu_id": 1, "menu_item_id": item_id, "quantity": quantity,
    })


def edit_item(api, item_id, **changes):
    response = api.patch(f"{MENU_ITEMS}/{item_id}", json=changes)
    assert response.status_code == 200


def place_order(api, quantity=1):
    assert add_to_cart(api, quantity=quantity).status_code == 200
    response = api.post(CHECKOUT)
    assert response.status_code == 201
    return response.json()


def set_status(api, order_id, status):
    return api.patch(f"/orders/{order_id}/status", params={"new_status": status})


def make_ready(api, order_id):
    for status in ("confirmed", "preparing", "ready"):
        assert set_status(api, order_id, status).status_code == 200


def assert_checkout_refused(api, data_files, status_code=409):
    """Checkout fails and neither the carts nor the orders file changes."""
    carts_before, orders_before = read(data_files["carts"]), read(data_files["orders"])

    response = api.post(CHECKOUT)

    assert response.status_code == status_code
    assert read(data_files["carts"]) == carts_before
    assert read(data_files["orders"]) == orders_before
    return response.json()["detail"]


# --- Successful checkout ---

def test_checkout_of_several_items_creates_one_complete_order(api, data_files):
    edit_item(api, FRIES, available=True)
    add_to_cart(api, BURGER, 2)
    add_to_cart(api, FRIES, 3)

    response = api.post(CHECKOUT)

    assert response.status_code == 201
    order = response.json()
    assert [(i["menu_item_id"], i["name"], i["price"], i["quantity"]) for i in order["items"]] == [
        (BURGER, "Test Burger", 9.99, 2),
        (FRIES, "Test Fries", 3.99, 3),
    ]
    assert order["subtotal"] == order["total"] == 31.95
    assert order["customerId"] == CASEY_ID
    assert order["deliveryAddress"]["street"] == "1 Test Street"
    assert order["status"] == "pending"
    assert read(data_files["orders"]) == [order]
    assert api.get(f"{CART}{CART_QUERY}").json()["items"] == []


def test_consecutive_checkouts_create_separate_orders(api, data_files):
    first = place_order(api, quantity=1)
    second = place_order(api, quantity=2)

    assert second["orderId"] == first["orderId"] + 1
    assert read(data_files["orders"]) == [first, second]


# --- Failed checkout ---

def test_checkout_without_a_cart_returns_404(api, data_files):
    assert_checkout_refused(api, data_files, status_code=404)


def test_checkout_when_restaurant_no_longer_exists(api, data_files, tmp_path):
    add_to_cart(api)
    (tmp_path / "restaurants.json").write_text("[]")

    assert "no longer exists" in assert_checkout_refused(api, data_files)


def test_checkout_can_be_retried_after_a_save_failure(api, data_files, monkeypatch):
    add_to_cart(api, quantity=2)

    def fail_save(orders):
        raise OSError("simulated persistence failure")

    with monkeypatch.context() as patch:
        patch.setattr("app.services.checkout_services.write_orders_file", fail_save)
        assert_checkout_refused(api, data_files, status_code=500)

    assert api.post(CHECKOUT).status_code == 201
    assert len(read(data_files["orders"])) == 1


# --- Empty or invalid cart ---

def test_checkout_of_a_cart_emptied_by_removing_its_item(api, data_files):
    add_to_cart(api)
    assert api.delete(f"{CART}/items/{BURGER}{CART_QUERY}&menu_id=1").status_code == 200

    assert assert_checkout_refused(api, data_files) == "Cart is empty"


def test_checkout_of_a_cleared_cart(api, data_files):
    add_to_cart(api)
    assert api.delete(f"{CART}{CART_QUERY}").status_code == 200

    assert assert_checkout_refused(api, data_files) == "Cart is empty"


@pytest.mark.parametrize("quantity", [0, -1, 1.5, "2", None, 100])
def test_checkout_rejects_an_invalid_stored_quantity(api, data_files, quantity):
    add_to_cart(api)
    carts = read(data_files["carts"])
    carts[0]["items"][0]["quantity"] = quantity
    data_files["carts"].write_text(json.dumps(carts))

    assert_checkout_refused(api, data_files)


def test_checkout_rejects_an_item_that_is_not_on_the_menu(api, data_files):
    add_to_cart(api)
    carts = read(data_files["carts"])
    carts[0]["items"][0]["menu_item_id"] = 999
    data_files["carts"].write_text(json.dumps(carts))

    assert "not found" in assert_checkout_refused(api, data_files)


@pytest.mark.parametrize("quantity", [0, -3])
def test_cart_refuses_a_non_positive_quantity(api, data_files, quantity):
    assert add_to_cart(api, quantity=quantity).status_code == 422
    assert read(data_files["carts"]) == []


# --- Unavailable menu item ---

def test_unavailable_item_cannot_be_added_to_the_cart(api, data_files):
    assert add_to_cart(api, FRIES).status_code == 404
    assert read(data_files["carts"]) == []


def test_one_unavailable_item_blocks_the_whole_order(api, data_files):
    edit_item(api, FRIES, available=True)
    add_to_cart(api, BURGER)
    add_to_cart(api, FRIES)
    edit_item(api, FRIES, available=False)

    assert assert_checkout_refused(api, data_files) == "Menu item 'Test Fries' is not available"


@pytest.mark.parametrize("fix", ["restore item", "remove item"])
def test_checkout_succeeds_once_the_unavailable_item_is_resolved(api, fix):
    edit_item(api, FRIES, available=True)
    add_to_cart(api, BURGER)
    add_to_cart(api, FRIES)
    edit_item(api, FRIES, available=False)
    assert api.post(CHECKOUT).status_code == 409

    if fix == "restore item":
        edit_item(api, FRIES, available=True)
        expected_total = 13.98
    else:
        assert api.delete(f"{CART}/items/{FRIES}{CART_QUERY}&menu_id=1").status_code == 200
        expected_total = 9.99

    response = api.post(CHECKOUT)
    assert response.status_code == 201
    assert response.json()["total"] == expected_total


# --- Recalculated totals ---

def test_totals_follow_every_cart_change(api):
    edit_item(api, FRIES, available=True)

    assert add_to_cart(api, BURGER, 1).json()["total"] == 9.99
    assert add_to_cart(api, BURGER, 1).json()["total"] == 19.98
    assert add_to_cart(api, FRIES, 2).json()["total"] == 27.96
    updated = api.patch(f"{CART}/items/{BURGER}{CART_QUERY}&menu_id=1", json={"quantity": 5})
    assert updated.json()["total"] == 57.93
    removed = api.delete(f"{CART}/items/{FRIES}{CART_QUERY}&menu_id=1")
    assert removed.json()["subtotal"] == removed.json()["total"] == 49.95
    assert api.delete(f"{CART}{CART_QUERY}").json()["total"] == 0


def test_totals_are_rounded_to_cents(api):
    edit_item(api, BURGER, price=0.1)

    assert add_to_cart(api, quantity=3).json()["total"] == 0.3
    assert api.post(CHECKOUT).json()["total"] == 0.3


@pytest.mark.parametrize("new_price, expected_total", [(12.5, 25.0), (5.0, 10.0)])
def test_checkout_recalculates_after_a_price_change(api, new_price, expected_total):
    add_to_cart(api, quantity=2)
    edit_item(api, BURGER, price=new_price)

    order = api.post(CHECKOUT).json()

    assert order["items"][0]["price"] == new_price
    assert order["subtotal"] == order["total"] == expected_total


def test_checkout_ignores_a_tampered_cart_price(api, data_files):
    add_to_cart(api, quantity=2)
    carts = read(data_files["carts"])
    carts[0]["items"][0]["price"] = 0.01
    data_files["carts"].write_text(json.dumps(carts))

    assert api.post(CHECKOUT).json()["total"] == 19.98


# --- Valid and invalid order-state transitions ---

def put_order_in_status(api, data_files, status):
    order = place_order(api)
    orders = read(data_files["orders"])
    orders[0]["status"] = status
    data_files["orders"].write_text(json.dumps(orders))
    return order["orderId"]


VALID_TRANSITIONS = [
    ("pending", "confirmed"),
    ("pending", "cancelled"),
    ("confirmed", "preparing"),
    ("confirmed", "cancelled"),
    ("preparing", "ready"),
]


@pytest.mark.parametrize("current, new", VALID_TRANSITIONS)
def test_valid_transition_is_saved(api, data_files, current, new):
    order_id = put_order_in_status(api, data_files, current)

    response = set_status(api, order_id, new)

    assert response.status_code == 200
    assert response.json()["status"] == new
    assert read(data_files["orders"])[0]["status"] == new


# Every other pairing, including skips, reversals, repeats, leaving a final state and unknown values
INVALID_TRANSITIONS = [
    (current, new)
    for current in ALL_STATUSES
    for new in ALL_STATUSES + ["unknown"]
    if (current, new) not in VALID_TRANSITIONS
]


@pytest.mark.parametrize("current, new", INVALID_TRANSITIONS)
def test_invalid_transition_is_refused_and_changes_nothing(api, data_files, current, new):
    order_id = put_order_in_status(api, data_files, current)
    before = read(data_files["orders"])

    assert set_status(api, order_id, new).status_code == 409
    assert read(data_files["orders"]) == before


def test_transition_table_matches_the_cases_tested_here():
    through_status_endpoint = {
        (current, new)
        for current, allowed in ORDER_STATUS_TRANSITIONS.items()
        for new in allowed
        if new not in DELIVERY_ONLY
    }
    assert through_status_endpoint == set(VALID_TRANSITIONS)


# --- Delivery progression and order/delivery consistency ---

def assert_states(data_files, order_status, delivery_status):
    order = read(data_files["orders"])[0]
    assert order["status"] == order_status
    assert order.get("delivery", {}).get("status") == delivery_status


def test_order_and_delivery_stay_consistent_from_checkout_to_completion(api, data_files):
    order = place_order(api)
    path = f"/orders/{order['orderId']}/delivery"
    make_ready(api, order["orderId"])
    assert_states(data_files, "ready", None)

    assert api.post(path).status_code == 201
    assert_states(data_files, "ready", "pending")

    assert api.patch(f"{path}/driver", json={"driver_id": 12}).status_code == 200
    assert_states(data_files, "ready", "assigned")

    assert api.patch(f"{path}/driver", json={"driver_id": 13}).status_code == 200
    assert api.get(path).json()["driver_id"] == 13

    assert api.patch(f"{path}/status", json={"status": "out_for_delivery"}).status_code == 200
    assert_states(data_files, "out_for_delivery", "out_for_delivery")

    assert api.post(f"{path}/complete").status_code == 200
    assert_states(data_files, "delivered", "delivered")

    saved = read(data_files["orders"])[0]
    assert saved["delivery"] == {"order_id": order["orderId"], "driver_id": 13, "status": "delivered"}
    # Delivery progress never rewrites what was ordered
    assert saved["items"] == order["items"]
    assert saved["total"] == order["total"]


@pytest.mark.parametrize("status", [s for s in ALL_STATUSES if s != "ready"])
def test_delivery_can_only_be_created_for_a_ready_order(api, data_files, status):
    order_id = put_order_in_status(api, data_files, status)

    assert api.post(f"/orders/{order_id}/delivery").status_code == 409
    assert "delivery" not in read(data_files["orders"])[0]


@pytest.mark.parametrize("method, suffix, body", [
    ("PATCH", "/status", {"status": "out_for_delivery"}),
    ("POST", "/complete", None),
])
def test_delivery_steps_cannot_be_skipped(api, data_files, method, suffix, body):
    order = place_order(api)
    make_ready(api, order["orderId"])
    path = f"/orders/{order['orderId']}/delivery"
    assert api.post(path).status_code == 201
    before = read(data_files["orders"])

    assert api.request(method, path + suffix, json=body).status_code == 409
    assert read(data_files["orders"]) == before


@pytest.mark.parametrize("failing_step", ["dispatch", "complete"])
def test_failed_delivery_save_leaves_order_and_delivery_in_step(api, data_files, monkeypatch, failing_step):
    order = place_order(api)
    make_ready(api, order["orderId"])
    path = f"/orders/{order['orderId']}/delivery"
    api.post(path)
    api.patch(f"{path}/driver", json={"driver_id": 12})
    if failing_step == "complete":
        api.patch(f"{path}/status", json={"status": "out_for_delivery"})
    before = read(data_files["orders"])

    def fail_save(orders):
        raise OSError("simulated persistence failure")

    monkeypatch.setattr(order_repository, "write_orders_file", fail_save)

    if failing_step == "dispatch":
        response = api.patch(f"{path}/status", json={"status": "out_for_delivery"})
    else:
        response = api.post(f"{path}/complete")

    assert response.status_code == 500
    assert read(data_files["orders"]) == before


# --- Report calculations from representative order data ---

def stored_order(order_id, restaurant_id, status, lines):
    """A stored order; lines are (menu_item_id, name, price, quantity)."""
    total = sum(Decimal(str(price)) * quantity for _, _, price, quantity in lines)
    return {
        "orderId": order_id,
        "customerId": CASEY_ID,
        "restaurant_id": restaurant_id,
        "restaurant_name": {101: "Test Bistro", 102: "Mock Diner"}[restaurant_id],
        "items": [
            {"menu_id": 1, "menu_item_id": item_id, "name": name, "price": price, "quantity": quantity}
            for item_id, name, price, quantity in lines
        ],
        "total": float(total),
        "status": status,
    }


@pytest.fixture
def representative_orders(data_files):
    burger, fries, pie = (1, "Burger", 9.99), (2, "Fries", 3.99), (1, "Pie", 0.1)
    orders = [
        stored_order(1, 101, "delivered", [(*burger, 2), (*fries, 1)]),  # 23.97
        stored_order(2, 101, "delivered", [(*burger, 1)]),               # 9.99
        stored_order(3, 102, "delivered", [(*pie, 1)]),                  # 0.10
        stored_order(4, 102, "delivered", [(*pie, 2)]),                  # 0.20
        stored_order(5, 101, "cancelled", [(*burger, 50)]),
        stored_order(6, 102, "pending", [(*pie, 4)]),
        stored_order(7, 101, "out_for_delivery", [(*fries, 5)]),
    ]
    data_files["orders"].write_text(json.dumps(orders))
    return orders


def test_revenue_counts_only_delivered_orders_with_exact_cents(api, representative_orders):
    report = api.get("/reports/revenue-by-restaurant").json()["revenue_by_restaurant"]

    assert [(r["restaurant_id"], r["restaurant_name"], Decimal(r["revenue"])) for r in report] == [
        (101, "Test Bistro", Decimal("33.96")),
        (102, "Mock Diner", Decimal("0.30")),
    ]


def test_item_quantities_include_every_order_except_cancelled(api, representative_orders):
    report = api.get("/reports/most-ordered-items").json()["most_ordered_items"]

    assert [(r["restaurant_id"], r["name"], r["quantity_ordered"]) for r in report] == [
        (102, "Pie", 7),
        (101, "Fries", 6),
        (101, "Burger", 3),
    ]


def test_status_counts_cover_every_order(api, representative_orders):
    counts = api.get("/reports/orders-by-status").json()["order_counts"]

    assert counts == {"cancelled": 1, "delivered": 4, "out_for_delivery": 1, "pending": 1}
    assert sum(counts.values()) == len(representative_orders)


def test_reports_reflect_orders_made_through_the_real_workflow(api):
    delivered = place_order(api, quantity=2)
    cancelled = place_order(api, quantity=7)
    assert set_status(api, cancelled["orderId"], "cancelled").status_code == 200
    make_ready(api, delivered["orderId"])
    path = f"/orders/{delivered['orderId']}/delivery"
    assert api.post(path).status_code == 201
    assert api.patch(f"{path}/driver", json={"driver_id": 12}).status_code == 200
    assert api.patch(f"{path}/status", json={"status": "out_for_delivery"}).status_code == 200
    assert api.get("/reports/revenue-by-restaurant").json()["revenue_by_restaurant"] == []

    assert api.post(f"{path}/complete").status_code == 200

    revenue = api.get("/reports/revenue-by-restaurant").json()["revenue_by_restaurant"]
    assert Decimal(revenue[0]["revenue"]) == Decimal("19.98")
    items = api.get("/reports/most-ordered-items").json()["most_ordered_items"]
    assert items[0]["quantity_ordered"] == 2
    assert api.get("/reports/orders-by-status").json()["order_counts"] == {"cancelled": 1, "delivered": 1}

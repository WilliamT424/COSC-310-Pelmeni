"""Regression tests for weaknesses found while refining the system."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.repositories import cart_repository, customer_repositories, restaurant_repositories
from app.schemas.cart import MAX_ITEM_QUANTITY
from app.services import cart_services
from auth_support import CASEY_EMAIL, CASEY_ID, PASSWORD, login

CART = f"/customers/{CASEY_ID}/cart"
ITEMS = f"{CART}/items"
LINE = {"restaurant_id": 101, "menu_id": 1, "menu_item_id": 1}
LINE_QUERY = {"restaurant_id": 101, "menu_id": 1}
REGISTRATION = {
    "name": "New Person", "email": "new.person@example.com", "password": "password123",
    "street": "1 Street", "city": "Kelowna", "province": "BC", "postal_code": "V1V 1V1", "country": "Canada",
}


@pytest.fixture
def casey(auth_client, customer_headers):
    auth_client.headers.update(customer_headers)
    return auth_client


# --- quantity limit is enforced by the cart, not only at checkout ---

@pytest.mark.parametrize("quantity, status", [(MAX_ITEM_QUANTITY, 200), (MAX_ITEM_QUANTITY + 1, 422)])
def test_cart_enforces_the_quantity_limit_when_adding(casey, quantity, status):
    assert casey.post(ITEMS, json={**LINE, "quantity": quantity}).status_code == status


def test_repeated_additions_cannot_exceed_the_limit(casey, data_files):
    assert casey.post(ITEMS, json={**LINE, "quantity": 60}).status_code == 200
    before = data_files["carts"].read_text()

    response = casey.post(ITEMS, json={**LINE, "quantity": 40})

    assert response.status_code == 409
    assert "exceeds the maximum" in response.json()["detail"]
    assert data_files["carts"].read_text() == before


def test_update_cannot_exceed_the_limit(casey):
    casey.post(ITEMS, json={**LINE, "quantity": 1})

    response = casey.patch(f"{ITEMS}/1", params=LINE_QUERY, json={"quantity": MAX_ITEM_QUANTITY + 1})

    assert response.status_code == 422


def test_cart_item_requires_a_restaurant(casey):
    assert casey.post(ITEMS, json={"menu_id": 1, "menu_item_id": 1, "quantity": 1}).status_code == 422


@pytest.mark.parametrize("item_id, detail", [(2, "Menu item 'Test Fries' is not available"), (99, "Menu item not found")])
def test_cart_explains_why_an_item_was_refused(casey, item_id, detail):
    response = casey.post(ITEMS, json={**LINE, "menu_item_id": item_id, "quantity": 1})

    assert response.status_code == 404
    assert response.json()["detail"] == detail


# --- email validation ---

@pytest.mark.parametrize("email", ["abc", "a@b", "a b@example.com", "@example.com"])
def test_registration_rejects_a_malformed_email(auth_client, data_files, email):
    before = data_files["customers"].read_text()

    assert auth_client.post("/customers", json={**REGISTRATION, "email": email}).status_code == 422
    assert data_files["customers"].read_text() == before


def test_update_rejects_a_malformed_email(casey):
    assert casey.patch(f"/customers/{CASEY_ID}", json={"email": "abc"}).status_code == 422


def test_email_uniqueness_ignores_case(auth_client):
    response = auth_client.post("/customers", json={**REGISTRATION, "email": CASEY_EMAIL.upper()})

    assert response.status_code == 409


def test_login_ignores_email_case(auth_client):
    assert login(auth_client, CASEY_EMAIL.upper(), PASSWORD).status_code == 200


# --- storage and stored-data failures give a described error ---

@pytest.mark.parametrize("contents, detail", [
    ("{broken", "Unable to access stored data."),
    ('[{"id": 1}]', "Stored data is invalid."),
])
def test_bad_data_file_returns_a_described_500(client, data_files, contents, detail):
    data_files["restaurants"].write_text(contents)

    response = client.get("/restaurants")

    assert response.status_code == 500
    assert response.json() == {"detail": detail}


# --- concurrent writes do not lose updates ---

def run_together(function, arguments):
    with ThreadPoolExecutor(max_workers=8) as executor:
        return list(executor.map(function, arguments))


def slow_down_reads(monkeypatch, repository, name):
    """Widen the gap between read and write so a missing lock would show up reliably."""
    original = getattr(repository, name)

    def slow(*args):
        data = original(*args)
        time.sleep(0.005)
        return data

    monkeypatch.setattr(repository, name, slow)


def test_concurrent_restaurant_creation_keeps_every_restaurant(monkeypatch, data_files):
    slow_down_reads(monkeypatch, restaurant_repositories, "read_restaurants_file")
    new = [{"name": f"R{n}", "rating": 1, "cuisine": "C", "deliveryTime": 1} for n in range(12)]

    created = run_together(restaurant_repositories.add_restaurant, new)

    stored = json.loads(data_files["restaurants"].read_text())
    assert len(stored) == 2 + len(new)
    assert len({restaurant["id"] for restaurant in created}) == len(new)


def test_concurrent_registration_allows_an_email_only_once(monkeypatch, data_files):
    slow_down_reads(monkeypatch, customer_repositories, "read_customers_file")

    def register(_):
        try:
            customer_repositories.add_customer({"email": "race@example.com"})
            return True
        except customer_repositories.EmailTaken:
            return False

    assert run_together(register, range(8)).count(True) == 1


def test_concurrent_cart_additions_are_all_counted(monkeypatch, data_files):
    slow_down_reads(monkeypatch, cart_repository, "read_carts_file")

    run_together(lambda _: cart_services.add_item_to_cart(CASEY_ID, 101, 1, 1, 1), range(12))

    carts = json.loads(data_files["carts"].read_text())
    assert len(carts) == 1
    assert carts[0]["items"][0]["quantity"] == 12

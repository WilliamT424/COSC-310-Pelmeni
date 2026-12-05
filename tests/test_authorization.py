import json

import pytest

from auth_support import (
    CASEY_EMAIL, CASEY_ID, USER_PATH, MISSING_ID, OTHER_CUSTOMER_ID,
    NEW_RESTAURANT, PROTECTED_OPERATIONS,
    PUBLIC_AUTH_PATHS, PUBLIC_READ_PATHS, bearer, send, tamper, token_for,
)

pytestmark = pytest.mark.usefixtures("isolated_users")

operations = pytest.mark.parametrize(
    "method, path, body, ok_status",
    [op[1:] for op in PROTECTED_OPERATIONS],
    ids=[op[0] for op in PROTECTED_OPERATIONS],
)

OWN_ACCOUNT = USER_PATH.format(user_id=CASEY_ID)
OTHER_ACCOUNT = USER_PATH.format(user_id=OTHER_CUSTOMER_ID)
MISSING_ACCOUNT = USER_PATH.format(user_id=MISSING_ID)
ACCOUNT_REQUESTS = pytest.mark.parametrize("method, body", [("GET", None), ("PATCH", {"name": "Hijacked"})])


@ACCOUNT_REQUESTS
def test_account_without_token_returns_401(auth_client, method, body):
    response = send(auth_client, method, OTHER_ACCOUNT, body)
    assert response.status_code == 401
    assert response.headers["www-authenticate"].lower().startswith("bearer")


@ACCOUNT_REQUESTS
def test_account_with_invalid_token_returns_401(auth_client, method, body):
    tampered = bearer(tamper(token_for(auth_client, CASEY_EMAIL)))
    assert send(auth_client, method, OWN_ACCOUNT, body, tampered).status_code == 401
    assert send(auth_client, method, OWN_ACCOUNT, body, bearer("not-a-real-token")).status_code == 401


@ACCOUNT_REQUESTS
def test_account_of_another_customer_returns_403(auth_client, customer_headers, method, body):
    response = send(auth_client, method, OTHER_ACCOUNT, body, customer_headers)
    assert response.status_code == 403
    assert "detail" in response.json()


@ACCOUNT_REQUESTS
def test_account_that_does_not_exist_returns_403_not_404(auth_client, customer_headers, method, body):
    assert send(auth_client, method, MISSING_ACCOUNT, body, customer_headers).status_code == 403


def test_account_of_another_customer_with_invalid_body_returns_403_not_422(auth_client, customer_headers):
    assert send(auth_client, "PATCH", OTHER_ACCOUNT, {"name": ""}, customer_headers).status_code == 403


def test_forbidden_account_update_does_not_modify_data(auth_client, customer_headers, isolated_users):
    before = isolated_users.read_text()
    send(auth_client, "PATCH", OTHER_ACCOUNT, {"name": "Hijacked"}, customer_headers)
    assert json.loads(isolated_users.read_text()) == json.loads(before)


def test_account_ignores_spoofed_identity_headers(auth_client, customer_headers):
    spoofed = {**customer_headers, "X-User": str(OTHER_CUSTOMER_ID), "X-Customer-Id": str(OTHER_CUSTOMER_ID)}
    assert send(auth_client, "GET", OTHER_ACCOUNT, None, spoofed).status_code == 403


@operations
def test_manager_write_succeeds(auth_client, manager_headers, admin_headers, method, path, body, ok_status):
    headers = admin_headers if method == "POST" and path == "/restaurants" else manager_headers
    assert send(auth_client, method, path, body, headers).status_code == ok_status


def test_manager_invalid_body_returns_422(auth_client, admin_headers):
    assert send(auth_client, "POST", "/restaurants", {"name": "No Rating"}, admin_headers).status_code == 422


def test_manager_missing_resource_returns_404(auth_client, admin_headers):
    assert send(auth_client, "PATCH", "/restaurants/999", {"name": "x"}, admin_headers).status_code == 404


def test_manager_create_is_visible_to_everyone(auth_client, admin_headers):
    response = send(auth_client, "POST", "/restaurants", NEW_RESTAURANT, admin_headers)
    assert response.status_code == 201
    created = response.json()
    assert auth_client.get(f"/restaurants/{created['id']}").json()["name"] == NEW_RESTAURANT["name"]


def test_public_reads_work_without_token(auth_client):
    for path in PUBLIC_READ_PATHS:
        assert auth_client.get(path).status_code == 200, f"GET {path} should be public"


def test_public_reads_work_with_token(auth_client, customer_headers):
    assert auth_client.get("/restaurants", headers=customer_headers).status_code == 200


KNOWN_PROTECTED = {
    ("POST", "/restaurants"), ("PATCH", "/restaurants/{restaurant_id}"),
    ("POST", "/restaurants/{restaurant_id}/menus/{menu_id}/items"),
    ("PATCH", "/restaurants/{restaurant_id}/menus/{menu_id}/items/{item_id}"),
}


def _write_routes():
    from app.main import app
    # The OpenAPI schema lists every route, including those added through routers
    for path, operations_by_method in app.openapi()["paths"].items():
        if path in PUBLIC_AUTH_PATHS:
            continue
        for method in {m.upper() for m in operations_by_method} & {"POST", "PUT", "PATCH", "DELETE"}:
            yield method, path


def _write_route_params():
    for method, path in sorted(_write_routes()):
        yield pytest.param(method, path, id=f"{method}-{path}")


@pytest.mark.parametrize("method, path", list(_write_route_params()))
def test_every_write_route_requires_authentication(auth_client, method, path):
    concrete_path = (path.replace("{restaurant_id}", "101").replace("{menu_id}", "1")
                     .replace("{item_id}", "1").replace("{order_id}", "1")
                     .replace("{customer_id}", str(CASEY_ID))
                     .replace("{user_id}", str(CASEY_ID)))
    assert send(auth_client, method, concrete_path, {}).status_code == 401, f"{method} {path} is not protected"


def test_write_route_discovery_finds_all_known_operations():
    customer_routes = {("PATCH", "/users/{user_id}"), ("POST", "/users/{user_id}/deactivate")}
    assert KNOWN_PROTECTED | customer_routes <= set(_write_routes())

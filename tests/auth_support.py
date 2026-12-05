import functools

import pytest

from app.services.passwords import hash_password

LOGIN_PATH = "/auth/login"
ME_PATH = "/auth/me"
USER_PATH = "/users/{user_id}"
CUSTOMER_PATH = "/users/{customer_id}"
USERS_PATH = "/users"

REGISTER_PATH = "/users"
PUBLIC_AUTH_PATHS = {REGISTER_PATH, LOGIN_PATH, USERS_PATH}
RESTAURANT_OWNER = "restaurant-owner"

PASSWORD = "S3cure-pass!"

not_implemented = pytest.mark.xfail(
    reason="planned feature, not implemented in the backend yet", strict=True,
)

# userId is an int in storage; the JWT "sub" claim is its string form.
CASEY_ID, CASEY_EMAIL = 9001, "casey.customer@example.com"
MORGAN_ID, MORGAN_EMAIL = 9002, "morgan.owner@example.com"
INACTIVE_ID, INACTIVE_EMAIL = 9003, "ian.inactive@example.com"
NO_PASSWORD_ID, NO_PASSWORD_EMAIL = 9004, "nora.nopassword@example.com"
ADMIN_ID, ADMIN_EMAIL = 9005, "alex.admin@example.com"
OTHER_CUSTOMER_ID, OTHER_CUSTOMER_EMAIL = 9006, "jordan.customer@example.com"
MISSING_ID = 999999


@functools.cache
def _hashed_password():
    return hash_password(PASSWORD)


def _user(user_id, name, email, role="customer", active=True, with_password=True):
    user = {
        "userId": user_id,
        "name": name,
        "email": email,
        "role": role,
        "deliveryAddress": {
            "street": "1 Test Street", "city": "Kelowna", "province": "BC",
            "postal_code": "V1V 1V1", "country": "Canada",
        },
        "status": active,
    }
    if with_password:
        user["hashed_password"] = _hashed_password()
    if role != "customer":
        del user["deliveryAddress"]
    if role == RESTAURANT_OWNER:
        user["restaurant_id"] = 101
    return user


def sample_users():
    return [
        _user(CASEY_ID, "Casey Customer", CASEY_EMAIL),
        _user(MORGAN_ID, "Morgan Owner", MORGAN_EMAIL, role=RESTAURANT_OWNER),
        _user(INACTIVE_ID, "Ian Inactive", INACTIVE_EMAIL, active=False),
        _user(NO_PASSWORD_ID, "Nora NoPassword", NO_PASSWORD_EMAIL, role="admin", with_password=False),
        _user(ADMIN_ID, "Alex Admin", ADMIN_EMAIL, role="admin"),
        _user(OTHER_CUSTOMER_ID, "Jordan Customer", OTHER_CUSTOMER_EMAIL),
    ]


NEW_RESTAURANT = {"name": "Auth Cafe", "rating": 4.2, "cuisine": "Fusion", "deliveryTime": 20}
NEW_ITEM = {"name": "Soda", "description": "Cold", "price": 2.5, "available": True}

PROTECTED_OPERATIONS = [
    ("create-restaurant", "POST", "/restaurants", NEW_RESTAURANT, 201),
    ("update-restaurant", "PATCH", "/restaurants/101", {"name": "Renamed Bistro"}, 200),
    ("add-menu-item", "POST", "/restaurants/101/menus/1/items", NEW_ITEM, 201),
    ("update-menu-item", "PATCH", "/restaurants/101/menus/1/items/1", {"price": 12.5}, 200),
]

PUBLIC_READ_PATHS = [
    "/",
    "/health",
    "/restaurants",
    "/restaurants/search?cuisine=test",
    "/restaurants/101",
    "/restaurants/101/menus",
    "/restaurants/101/menus/1/items",
    "/restaurants/101/menus/1/items/1",
]


def login(client, email, password=PASSWORD):
    return client.post(LOGIN_PATH, json={"email": email, "password": password})


def token_for(client, email, password=PASSWORD):
    response = login(client, email, password)
    assert response.status_code == 200
    return response.json()["access_token"]


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def send(client, method, path, body=None, headers=None):
    return client.request(method, path, json=body, headers=headers)


def tamper(token):
    header, payload, signature = token.split(".")
    return ".".join([header, payload, ("A" if signature[0] != "A" else "B") + signature[1:]])

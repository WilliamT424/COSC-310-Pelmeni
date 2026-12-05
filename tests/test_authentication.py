from datetime import datetime, timedelta, timezone

import jwt
import pytest

from auth_support import (
    CASEY_EMAIL, CASEY_ID, INACTIVE_EMAIL, LOGIN_PATH,
    RESTAURANT_OWNER, MISSING_ID, MORGAN_EMAIL,
    MORGAN_ID, ME_PATH, NO_PASSWORD_EMAIL, PASSWORD,
    ADMIN_ID, ADMIN_EMAIL, OTHER_CUSTOMER_ID, OTHER_CUSTOMER_EMAIL,
    bearer, login, tamper, token_for,
)

pytestmark = pytest.mark.usefixtures("isolated_users")


def make_token(secret=None, **claims):
    from app.services.auth_services import SECRET_KEY

    payload = {
        "sub": str(CASEY_ID),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        **claims
    }
    payload = {
        key: value for key, value in payload.items()
        if value is not None
    }

    return jwt.encode(payload, secret or SECRET_KEY, algorithm="HS256")


def test_login_with_valid_credentials_returns_token(auth_client):
    response = login(auth_client, CASEY_EMAIL)
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["access_token"], str) and body["access_token"]
    assert body["token_type"].lower() == "bearer"


def test_login_token_identifies_customer_and_expires(auth_client):
    from app.services.auth_services import decode_access_token

    claims = decode_access_token(token_for(auth_client, CASEY_EMAIL))
    assert claims["sub"] == str(CASEY_ID)
    assert datetime.fromtimestamp(claims["exp"], timezone.utc) > datetime.now(timezone.utc)


def test_login_response_does_not_leak_password(auth_client):
    body = login(auth_client, CASEY_EMAIL).json()
    assert PASSWORD not in str(body)
    assert not any("password" in key.lower() or "hash" in key.lower() for key in body)


def test_login_wrong_password_returns_401(auth_client):
    assert login(auth_client, CASEY_EMAIL, "wrong-password").status_code == 401


def test_login_failures_are_indistinguishable(auth_client):
    wrong_password = login(auth_client, CASEY_EMAIL, "wrong-password")
    unknown_email = login(auth_client, "nobody@example.com", "wrong-password")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_login_inactive_account_returns_401(auth_client):
    assert login(auth_client, INACTIVE_EMAIL).status_code == 401


def test_login_account_without_password_returns_401(auth_client):
    assert login(auth_client, NO_PASSWORD_EMAIL, PASSWORD).status_code == 401


def test_login_empty_password_returns_422(auth_client):
    assert login(auth_client, CASEY_EMAIL, "").status_code == 422


@pytest.mark.parametrize("body", [
    {},
    {"email": CASEY_EMAIL},
    {"password": PASSWORD}
])
def test_login_missing_fields_returns_422(auth_client, body):
    assert auth_client.post(LOGIN_PATH, json=body).status_code == 422


@pytest.mark.parametrize("email, user_id, name, role", [
    (CASEY_EMAIL, CASEY_ID, "Casey Customer", "customer"),
    (MORGAN_EMAIL, MORGAN_ID, "Morgan Owner", RESTAURANT_OWNER),
    (ADMIN_EMAIL, ADMIN_ID, "Alex Admin", "admin"),
    (OTHER_CUSTOMER_EMAIL, OTHER_CUSTOMER_ID, "Jordan Customer", "customer"),
])
def test_me_returns_authenticated_user(auth_client, email, user_id, name, role):
    response = auth_client.get(
        ME_PATH,
        headers=bearer(token_for(auth_client, email))
    )

    assert response.status_code == 200

    expected = {
        "userId": user_id,
        "name": name,
        "email": email,
        "role": role
    }

    if role == RESTAURANT_OWNER:
        expected["restaurant_id"] = 101

    assert response.json() == expected


def test_me_distinguishes_between_customers(auth_client):
    casey = token_for(auth_client, CASEY_EMAIL)
    jordan = token_for(auth_client, OTHER_CUSTOMER_EMAIL)

    assert auth_client.get(
        ME_PATH, headers=bearer(casey)
    ).json()["userId"] == CASEY_ID

    assert auth_client.get(
        ME_PATH, headers=bearer(jordan)
    ).json()["userId"] == OTHER_CUSTOMER_ID


def test_me_does_not_leak_password_hash(auth_client):
    body = auth_client.get(
        ME_PATH,
        headers=bearer(token_for(auth_client, CASEY_EMAIL))
    ).json()

    assert not any("password" in key.lower() or "hash" in key.lower() for key in body)


def test_me_without_token_returns_401(auth_client):
    response = auth_client.get(ME_PATH)

    assert response.status_code == 401
    assert "detail" in response.json()
    assert response.headers["www-authenticate"].lower().startswith("bearer")


@pytest.mark.parametrize("header", [
    "Bearer",
    "Bearer not-a-real-token",
    "Basic YWxpY2U6cGFzc3dvcmQ=",
    "",
])
def test_me_with_invalid_credentials_returns_401(auth_client, header):
    assert auth_client.get(
        ME_PATH,
        headers={"Authorization": header}
    ).status_code == 401


def test_me_with_tampered_token_returns_401(auth_client):
    token = token_for(auth_client, CASEY_EMAIL)

    assert auth_client.get(
        ME_PATH,
        headers=bearer(tamper(token))
    ).status_code == 401


def test_me_with_token_signed_by_someone_else_returns_401(auth_client):
    forged = make_token(
        secret="not-the-real-secret-but-long-enough-for-hs256"
    )

    assert auth_client.get(
        ME_PATH,
        headers=bearer(forged)
    ).status_code == 401


def test_me_with_expired_token_returns_401(auth_client):
    expired = make_token(
        exp=datetime.now(timezone.utc) - timedelta(minutes=1)
    )

    assert auth_client.get(
        ME_PATH,
        headers=bearer(expired)
    ).status_code == 401


@pytest.mark.parametrize("claims", [
    {"exp": None},
    {"sub": None}
])
def test_me_with_incomplete_token_returns_401(auth_client, claims):
    assert auth_client.get(
        ME_PATH,
        headers=bearer(make_token(**claims))
    ).status_code == 401


@pytest.mark.parametrize("sub", [
    str(MISSING_ID),
    "CUST-0000",
    "-1"
])
def test_me_with_token_for_unknown_customer_returns_401(auth_client, sub):
    assert auth_client.get(
        ME_PATH,
        headers=bearer(make_token(sub=sub))
    ).status_code == 401


def test_me_with_token_of_deactivated_account_returns_401(auth_client, isolated_users):
    import json

    token = token_for(auth_client, CASEY_EMAIL)
    users = json.loads(isolated_users.read_text())

    next(
        user for user in users
        if user["userId"] == CASEY_ID
    )["status"] = False

    isolated_users.write_text(json.dumps(users))

    assert auth_client.get(
        ME_PATH,
        headers=bearer(token)
    ).status_code == 401


def test_me_ignores_spoofed_identity_headers(auth_client):
    token = token_for(auth_client, CASEY_EMAIL)

    spoofed = {
        **bearer(token),
        "X-User": str(MORGAN_ID),
        "X-Customer-Id": str(MORGAN_ID),
        "X-Role": "admin",
        "Role": "admin"
    }

    response = auth_client.get(ME_PATH, headers=spoofed)
    assert response.status_code == 200
    body = response.json()

    assert body["userId"] == CASEY_ID
    assert body["email"] == CASEY_EMAIL
    assert body["role"] == "customer"

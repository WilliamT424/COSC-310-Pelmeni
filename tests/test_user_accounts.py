import pytest
import json
from pydantic import ValidationError
from app.schemas.user import Address, UserCreate, User
from app.services import user_services
from app.repositories import user_repositories

@pytest.fixture
def sample_user():
    return UserCreate(name="Test User", email="test@example.com", password="test-password", street="123 Test Street", city="Kelowna", province="BC", postal_code="V1Y 1A1", country="Canada")

@pytest.fixture
def mock_user_repository(monkeypatch):
    users = []

    def mock_read_all():
        return users

    def mock_read(user_id):
        return [c for c in users if c["userId"] == user_id]

    def mock_write(user_id, user_data):
        if hasattr(user_data, "model_dump"):
            user_data = user_data.model_dump()

        existing = next((c for c in users if c["userId"] == user_id), None)

        if existing:
            existing.update(user_data)
        else:
            users.append(user_data)

        return True

    monkeypatch.setattr(user_services, "read_all_users_json_file", mock_read_all)
    monkeypatch.setattr(user_services, "read_user_json_file", mock_read)
    monkeypatch.setattr(user_services, "write_user_json_file", mock_write)

    return users

def test_register_user(sample_user, mock_user_repository):
    user = user_services.register_new_user(sample_user)

    assert user.name == "Test User"
    assert user.email == "test@example.com"
    assert user.status == True
    assert user.role == "customer"
    assert mock_user_repository[0]["role"] == "customer"
    assert "hashed_password" in mock_user_repository[0]
    assert mock_user_repository[0]["hashed_password"] != sample_user.password
    assert len(mock_user_repository) == 1


def test_public_registration_always_assigns_customer_role(sample_user, mock_user_repository):
    registration = UserCreate(**{**sample_user.model_dump(), "role": "admin"})

    user = user_services.register_new_user(registration)

    assert user.role == "customer"
    assert mock_user_repository[0]["role"] == "customer"


@pytest.mark.parametrize("role", ["customer", "restaurant-owner", "admin"])
def test_user_model_accepts_supported_roles(role):
    user = User(
        userId=1,
        name="Test User",
        email="test@example.com",
        deliveryAddress=Address(
            street="123 Test Street",
            city="Kelowna",
            province="BC",
            postal_code="V1Y 1A1",
            country="Canada",
        ),
        status=True,
        role=role,
    )

    assert user.role == role


def test_user_model_rejects_unsupported_role():
    with pytest.raises(ValidationError):
        User(
            userId=1,
            name="Test User",
            email="test@example.com",
            deliveryAddress={
                "street": "123 Test Street",
                "city": "Kelowna",
                "province": "BC",
                "postal_code": "V1Y 1A1",
                "country": "Canada",
            },
            status=True,
            role="manager",
        )


def test_retrieve_user(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)
    user = user_services.get_user(registered.userId)

    assert user.userId == registered.userId
    assert user.name == "Test User"
    assert user.email == "test@example.com"


def test_retrieve_nonexistent_user(mock_user_repository):
    user = user_services.get_user(999)

    assert user is None


def test_update_user_information(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)

    updated = user_services.update_user(registered.userId, {"name": "Updated Name", "email": "updated@example.com"})

    assert updated.name == "Updated Name"
    assert updated.email == "updated@example.com"


def test_update_delivery_address(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)

    updated = user_services.update_user(registered.userId, {"street": "456 New Street", "city": "Vancouver"})

    assert updated.deliveryAddress.street == "456 New Street"
    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.province == "BC"


def test_deactivate_user(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)

    deactivated = user_services.deactivate_user(registered.userId)

    assert deactivated.userId == registered.userId
    assert deactivated.status == False


def test_deactivate_nonexistent_user(mock_user_repository):
    user = user_services.deactivate_user(999)

    assert user == None

def test_read_all_users(tmp_path):
    file_path = tmp_path / "users.json"
    users = [{"userId": 1, "name": "John"}, {"userId": 2, "name": "Jane"}]
    file_path.write_text(json.dumps(users))

    result = user_repositories.read_all_users_json_file(file_path)

    assert len(result) == 2
    assert result[0]["name"] == "John"
    assert result[1]["name"] == "Jane"

def test_read_user_by_id(tmp_path):
    file_path = tmp_path / "users.json"
    users = [{"userId": 1, "name": "John"}, {"userId": 2, "name": "Jane"}]
    file_path.write_text(json.dumps(users))

    result = user_repositories.read_user_json_file(2, file_path)

    assert len(result) == 1
    assert result[0]["name"] == "Jane"

def test_write_new_user_preserves_existing(tmp_path):
    file_path = tmp_path / "users.json"
    users = [{"userId": 1, "name": "John"}]
    file_path.write_text(json.dumps(users))

    new_user = {"userId": 2, "name": "Jane"}
    user_repositories.write_user_json_file(2, new_user, file_path)

    result = json.loads(file_path.read_text())

    assert len(result) == 2
    assert result[0]["name"] == "John"
    assert result[1]["name"] == "Jane"

def test_update_existing_user(tmp_path):
    file_path = tmp_path / "users.json"
    users = [{"userId": 1, "name": "John", "email": "john@example.com"}]
    file_path.write_text(json.dumps(users))

    updated_user = {"userId": 1, "name": "Updated John", "email": "new@example.com"}
    user_repositories.write_user_json_file(1, updated_user, file_path)

    result = json.loads(file_path.read_text())

    assert len(result) == 1
    assert result[0]["name"] == "Updated John"
    assert result[0]["email"] == "new@example.com"

def test_update_name_preserves_other_information(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)

    updated = user_services.update_user(registered.userId, {"name": "New Name"})

    assert updated.name == "New Name"
    assert updated.email == "test@example.com"
    assert updated.deliveryAddress.street == "123 Test Street"

def test_update_one_address_field(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)

    updated = user_services.update_user(registered.userId, {"city": "Vancouver"})

    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.street == "123 Test Street"
    assert updated.deliveryAddress.province == "BC"
    assert updated.deliveryAddress.postal_code == "V1Y 1A1"
    assert updated.deliveryAddress.country == "Canada"

def test_deactivation_is_saved(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)

    user_services.deactivate_user(registered.userId)

    assert mock_user_repository[0]["status"] == False

@pytest.fixture
def real_user_repository(tmp_path, monkeypatch):
    file_path = tmp_path / "users.json"
    users = [{
        "userId": 1,
        "name": "John",
        "email": "john@example.com",
        "deliveryAddress": {
            "street": "123 Test Street",
            "city": "Kelowna",
            "province": "BC",
            "postal_code": "V1Y 1A1",
            "country": "Canada"
        },
        "status": True
    }]
    file_path.write_text(json.dumps(users))

    def write_user(user_id, user_data):
        if hasattr(user_data, "model_dump"):
            user_data = user_data.model_dump()

        return user_repositories.write_user_json_file(
            user_id,
            user_data,
            file_path
        )

    monkeypatch.setattr(
        user_services,
        "write_user_json_file",
        write_user
    )

    monkeypatch.setattr(user_services, "read_all_users_json_file", lambda: user_repositories.read_all_users_json_file(file_path))
    monkeypatch.setattr(user_services, "read_user_json_file", lambda user_id: user_repositories.read_user_json_file(user_id, file_path))
    return file_path


def test_register_user_integration(sample_user, real_user_repository):
    user = user_services.register_new_user(sample_user)
    saved = json.loads(real_user_repository.read_text())
    assert isinstance(user, User)
    assert user.name == "Test User"
    assert len(saved) == 2


def test_retrieve_user_integration(real_user_repository):
    user = user_services.get_user(1)
    assert user.name == "John"
    assert user.email == "john@example.com"


def test_update_user_integration(real_user_repository):
    user = user_services.update_user(1, {"name": "Updated John"})
    saved = json.loads(real_user_repository.read_text())
    assert user.name == "Updated John"
    assert saved[0]["name"] == "Updated John"


def test_deactivate_user_integration(real_user_repository):
    user = user_services.deactivate_user(1)
    saved = json.loads(real_user_repository.read_text())
    assert user.status is False
    assert saved[0]["status"] is False


def test_register_duplicate_email(sample_user, mock_user_repository):
    user_services.register_new_user(sample_user)
    duplicate = user_services.register_new_user(sample_user)
    
    assert len(mock_user_repository) == 1
    assert duplicate == "Please update your existing account instead of creating a new one."

def test_update_nonexistent_user(mock_user_repository):
    result = user_services.update_user(999, {"name": "New Name"})
    assert result == None

def test_update_multiple_address_fields(sample_user, mock_user_repository):
    registered = user_services.register_new_user(sample_user)
    updated = user_services.update_user(registered.userId, {"street": "456 New Street", "city": "Vancouver", "province": "ON", "postal_code": "K1A 0B1", "country": "Canada"})
    assert updated.deliveryAddress.street == "456 New Street"
    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.province == "ON"
    assert updated.deliveryAddress.postal_code == "K1A 0B1"
    assert updated.deliveryAddress.country == "Canada"

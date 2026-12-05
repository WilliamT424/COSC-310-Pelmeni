import pytest
import json
from app.schemas.user import UserCreate, Customer
from app.services import user_services
from app.repositories import user_repositories

@pytest.fixture
def sample_customer():
    return UserCreate(name="Test Customer", email="test@example.com", password="TestPassword123!", street="123 Test Street", city="Kelowna", province="BC", postal_code="V1Y 1A1", country="Canada")

@pytest.fixture
def mock_customer_repository(monkeypatch):
    customers = []

    def mock_read_all():
        return customers

    def mock_read(user_id):
        return [c for c in customers if c["userId"] == user_id]

    def mock_write(user_id, user_data):
        if hasattr(user_data, "model_dump"):
            user_data = user_data.model_dump()

        existing = next((c for c in customers if c["userId"] == user_id), None)

        if existing:
            existing.update(user_data)
        else:
            customers.append(user_data)

        return True

    monkeypatch.setattr(user_services, "read_all_users_json_file", mock_read_all)
    monkeypatch.setattr(user_services, "read_user_json_file", mock_read)
    monkeypatch.setattr(user_services, "write_user_json_file", mock_write)

    return customers

def test_register_customer(sample_customer, mock_customer_repository):
    customer = user_services.register_new_user(sample_customer)

    assert customer.name == "Test Customer"
    assert customer.email == "test@example.com"
    assert customer.status == True
    assert customer.role == "customer"
    assert len(mock_customer_repository) == 1


def test_retrieve_customer(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)
    customer = user_services.get_user(registered.userId)

    assert customer.userId == registered.userId
    assert customer.name == "Test Customer"
    assert customer.email == "test@example.com"


def test_retrieve_nonexistent_customer(mock_customer_repository):
    customer = user_services.get_user(999)

    assert customer is None


def test_update_customer_information(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)

    updated = user_services.update_user(registered.userId, {"name": "Updated Name", "email": "updated@example.com"})

    assert updated.name == "Updated Name"
    assert updated.email == "updated@example.com"


def test_update_delivery_address(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)

    updated = user_services.update_user(registered.userId, {"street": "456 New Street", "city": "Vancouver"})

    assert updated.deliveryAddress.street == "456 New Street"
    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.province == "BC"


def test_deactivate_customer(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)

    deactivated = user_services.deactivate_user(registered.userId)

    assert deactivated.userId == registered.userId
    assert deactivated.status == False


def test_deactivate_nonexistent_customer(mock_customer_repository):
    customer = user_services.deactivate_user(999)

    assert customer is None

def test_read_all_customers(tmp_path):
    file_path = tmp_path / "users.json"
    customers = [
        {"userId": 1, "name": "John", "role": "customer"},
        {"userId": 2, "name": "Jane", "role": "customer"}
    ]
    file_path.write_text(json.dumps(customers))

    result = user_repositories.read_all_users_json_file(file_path)

    assert len(result) == 2
    assert result[0]["name"] == "John"
    assert result[1]["name"] == "Jane"

def test_read_customer_by_id(tmp_path):
    file_path = tmp_path / "users.json"
    customers = [
        {"userId": 1, "name": "John", "role": "customer"},
        {"userId": 2, "name": "Jane", "role": "customer"}
    ]
    file_path.write_text(json.dumps(customers))

    result = user_repositories.read_user_json_file(2, file_path)

    assert len(result) == 1
    assert result[0]["name"] == "Jane"

def test_write_new_customer_preserves_existing(tmp_path):
    file_path = tmp_path / "users.json"
    customers = [{"userId": 1, "name": "John", "role": "customer"}]
    file_path.write_text(json.dumps(customers))

    new_customer = {"userId": 2, "name": "Jane", "role": "customer"}
    user_repositories.write_user_json_file(2, new_customer, file_path)

    result = json.loads(file_path.read_text())

    assert len(result) == 2
    assert result[0]["name"] == "John"
    assert result[1]["name"] == "Jane"

def test_update_existing_customer(tmp_path):
    file_path = tmp_path / "users.json"
    customers = [{
        "userId": 1,
        "name": "John",
        "email": "john@example.com",
        "role": "customer"
    }]
    file_path.write_text(json.dumps(customers))

    updated_customer = {
        "userId": 1,
        "name": "Updated John",
        "email": "new@example.com",
        "role": "customer"
    }
    user_repositories.write_user_json_file(1, updated_customer, file_path)

    result = json.loads(file_path.read_text())

    assert len(result) == 1
    assert result[0]["name"] == "Updated John"
    assert result[0]["email"] == "new@example.com"

def test_update_name_preserves_other_information(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)

    updated = user_services.update_user(registered.userId, {"name": "New Name"})

    assert updated.name == "New Name"
    assert updated.email == "test@example.com"
    assert updated.deliveryAddress.street == "123 Test Street"

def test_update_one_address_field(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)

    updated = user_services.update_user(registered.userId, {"city": "Vancouver"})

    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.street == "123 Test Street"
    assert updated.deliveryAddress.province == "BC"
    assert updated.deliveryAddress.postal_code == "V1Y 1A1"
    assert updated.deliveryAddress.country == "Canada"

def test_deactivation_is_saved(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)

    user_services.deactivate_user(registered.userId)

    assert mock_customer_repository[0]["status"] == False

@pytest.fixture
def real_customer_repository(tmp_path, monkeypatch):
    file_path = tmp_path / "users.json"
    customers = [{
        "userId": 1,
        "name": "John",
        "email": "john@example.com",
        "role": "customer",
        "deliveryAddress": {
            "street": "123 Test Street",
            "city": "Kelowna",
            "province": "BC",
            "postal_code": "V1Y 1A1",
            "country": "Canada"
        },
        "status": True
    }]
    file_path.write_text(json.dumps(customers))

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


def test_register_customer_integration(sample_customer, real_customer_repository):
    customer = user_services.register_new_user(sample_customer)
    saved = json.loads(real_customer_repository.read_text())
    assert isinstance(customer, Customer)
    assert customer.name == "Test Customer"
    assert len(saved) == 2


def test_retrieve_customer_integration(real_customer_repository):
    customer = user_services.get_user(1)
    assert customer.name == "John"
    assert customer.email == "john@example.com"


def test_update_customer_integration(real_customer_repository):
    customer = user_services.update_user(1, {"name": "Updated John"})
    saved = json.loads(real_customer_repository.read_text())
    assert customer.name == "Updated John"
    assert saved[0]["name"] == "Updated John"


def test_deactivate_customer_integration(real_customer_repository):
    customer = user_services.deactivate_user(1)
    saved = json.loads(real_customer_repository.read_text())
    assert customer.status is False
    assert saved[0]["status"] is False


def test_register_duplicate_email(sample_customer, mock_customer_repository):
    user_services.register_new_user(sample_customer)

    result = user_services.register_new_user(sample_customer)

    assert result == "Please update your existing account instead of creating a new one."
    assert len(mock_customer_repository) == 1

def test_update_nonexistent_customer(mock_customer_repository):
    result = user_services.update_user(999, {"name": "New Name"})
    assert result is None

def test_update_multiple_address_fields(sample_customer, mock_customer_repository):
    registered = user_services.register_new_user(sample_customer)
    updated = user_services.update_user(registered.userId, {"street": "456 New Street", "city": "Vancouver", "province": "ON", "postal_code": "K1A 0B1", "country": "Canada"})
    assert updated.deliveryAddress.street == "456 New Street"
    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.province == "ON"
    assert updated.deliveryAddress.postal_code == "K1A 0B1"
    assert updated.deliveryAddress.country == "Canada"
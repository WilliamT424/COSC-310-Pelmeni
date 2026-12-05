import pytest
import json
from app.schemas.customer import CustomerCreate, Customer
from app.services import customer_services
from app.repositories import customer_repositories


@pytest.fixture
def sample_customer():
    return CustomerCreate(
        name="Test Customer", email="test@example.com", password="TestPassword123!",
        street="123 Test Street", city="Kelowna", province="BC", postal_code="V1Y 1A1", country="Canada",
    )


@pytest.fixture
def stored_customers(data_files):
    """Start with no customers; call the returned function to read what has been saved."""
    path = data_files["customers"]
    path.write_text("[]")
    return lambda: json.loads(path.read_text())


def test_register_customer(sample_customer, stored_customers):
    customer = customer_services.register_new_customer(sample_customer)

    assert customer.name == "Test Customer"
    assert customer.email == "test@example.com"
    assert customer.status is True
    assert len(stored_customers()) == 1


def test_retrieve_customer(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)
    customer = customer_services.retrieve_customer(registered.customerId)

    assert customer.customerId == registered.customerId
    assert customer.name == "Test Customer"
    assert customer.email == "test@example.com"


def test_retrieve_nonexistent_customer(stored_customers):
    customer = customer_services.retrieve_customer(999)

    assert customer is None


def test_update_customer_information(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)

    changes = {"name": "Updated Name", "email": "updated@example.com"}
    updated = customer_services.update_customer(registered.customerId, changes)

    assert updated.name == "Updated Name"
    assert updated.email == "updated@example.com"


def test_update_delivery_address(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)

    updated = customer_services.update_customer(registered.customerId, {"street": "456 New Street", "city": "Vancouver"})

    assert updated.deliveryAddress.street == "456 New Street"
    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.province == "BC"


def test_deactivate_customer(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)

    deactivated = customer_services.deactivate_customer(registered.customerId)

    assert deactivated.customerId == registered.customerId
    assert deactivated.status is False


def test_deactivate_nonexistent_customer(stored_customers):
    with pytest.raises(customer_services.CustomerNotFound):
        customer_services.deactivate_customer(999)


def test_read_all_customers(tmp_path):
    file_path = tmp_path / "customers.json"
    customers = [{"customerId": 1, "name": "John"}, {"customerId": 2, "name": "Jane"}]
    file_path.write_text(json.dumps(customers))

    result = customer_repositories.read_customers_file(file_path)

    assert [customer["name"] for customer in result] == ["John", "Jane"]


def test_read_customer_by_id(data_files):
    customers = [{"customerId": 1, "name": "John"}, {"customerId": 2, "name": "Jane"}]
    data_files["customers"].write_text(json.dumps(customers))

    assert customer_repositories.get_customer(2)["name"] == "Jane"


def test_add_customer_preserves_existing(data_files):
    data_files["customers"].write_text(json.dumps([{"customerId": 1, "name": "John", "email": "john@example.com"}]))

    added = customer_repositories.add_customer({"name": "Jane", "email": "jane@example.com"})

    result = json.loads(data_files["customers"].read_text())
    assert added["customerId"] == 2
    assert [customer["name"] for customer in result] == ["John", "Jane"]


def test_modify_existing_customer(data_files):
    data_files["customers"].write_text(json.dumps([{"customerId": 1, "name": "John", "email": "john@example.com"}]))

    customer_repositories.modify_customer(1, lambda c: c.update(name="Updated John", email="new@example.com"))

    result = json.loads(data_files["customers"].read_text())
    assert result == [{"customerId": 1, "name": "Updated John", "email": "new@example.com"}]


def test_update_name_preserves_other_information(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)

    updated = customer_services.update_customer(registered.customerId, {"name": "New Name"})

    assert updated.name == "New Name"
    assert updated.email == "test@example.com"
    assert updated.deliveryAddress.street == "123 Test Street"


def test_update_one_address_field(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)

    updated = customer_services.update_customer(registered.customerId, {"city": "Vancouver"})

    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.street == "123 Test Street"
    assert updated.deliveryAddress.province == "BC"
    assert updated.deliveryAddress.postal_code == "V1Y 1A1"
    assert updated.deliveryAddress.country == "Canada"


def test_deactivation_is_saved(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)

    customer_services.deactivate_customer(registered.customerId)

    assert stored_customers()[0]["status"] is False


@pytest.fixture
def real_customer_repository(data_files):
    file_path = data_files["customers"]
    customers = [{
        "customerId": 1,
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
    file_path.write_text(json.dumps(customers))
    return file_path


def test_register_customer_integration(sample_customer, real_customer_repository):
    customer = customer_services.register_new_customer(sample_customer)
    saved = json.loads(real_customer_repository.read_text())
    assert isinstance(customer, Customer)
    assert customer.name == "Test Customer"
    assert len(saved) == 2


def test_retrieve_customer_integration(real_customer_repository):
    customer = customer_services.retrieve_customer(1)
    assert customer.name == "John"
    assert customer.email == "john@example.com"


def test_update_customer_integration(real_customer_repository):
    customer = customer_services.update_customer(1, {"name": "Updated John"})
    saved = json.loads(real_customer_repository.read_text())
    assert customer.name == "Updated John"
    assert saved[0]["name"] == "Updated John"


def test_deactivate_customer_integration(real_customer_repository):
    customer = customer_services.deactivate_customer(1)
    saved = json.loads(real_customer_repository.read_text())
    assert customer.status is False
    assert saved[0]["status"] is False


def test_register_duplicate_email(sample_customer, stored_customers):
    customer_services.register_new_customer(sample_customer)
    with pytest.raises(customer_services.DuplicateEmail):
        customer_services.register_new_customer(sample_customer)

    assert len(stored_customers()) == 1


def test_update_nonexistent_customer(stored_customers):
    with pytest.raises(customer_services.CustomerNotFound):
        customer_services.update_customer(999, {"name": "New Name"})


def test_update_multiple_address_fields(sample_customer, stored_customers):
    registered = customer_services.register_new_customer(sample_customer)
    changes = {
        "street": "456 New Street", "city": "Vancouver", "province": "ON", "postal_code": "K1A 0B1", "country": "Canada",
    }
    updated = customer_services.update_customer(registered.customerId, changes)
    assert updated.deliveryAddress.street == "456 New Street"
    assert updated.deliveryAddress.city == "Vancouver"
    assert updated.deliveryAddress.province == "ON"
    assert updated.deliveryAddress.postal_code == "K1A 0B1"
    assert updated.deliveryAddress.country == "Canada"

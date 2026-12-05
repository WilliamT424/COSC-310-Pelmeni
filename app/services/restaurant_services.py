from app.errors import NotFoundError
from app.repositories import restaurant_repositories
from app.schemas.restaurant import Restaurant, RestaurantCreate


class RestaurantNotFound(NotFoundError):
    pass


def list_restaurants() -> list[dict]:
    """All restaurants. Raises pydantic.ValidationError if the stored data is malformed."""
    data = restaurant_repositories.read_restaurants_file()
    for restaurant in data:
        Restaurant(**restaurant)
    return data


def get_restaurant(restaurant_id: int) -> dict | None:
    return restaurant_repositories.get_restaurant(restaurant_id)


def require_restaurant(restaurant_id: int) -> dict:
    restaurant = get_restaurant(restaurant_id)
    if restaurant is None:
        raise RestaurantNotFound(f"Restaurant {restaurant_id} not found")
    return restaurant


def search_restaurants(name=None, cuisine=None, min_rating=None, max_delivery_time=None):
    """Return restaurants matching every provided filter (case-insensitive substring for name/cuisine)."""
    results = restaurant_repositories.read_restaurants_file()
    if name:
        results = [r for r in results if name.lower() in r["name"].lower()]
    if cuisine:
        results = [r for r in results if cuisine.lower() in r["cuisine"].lower()]
    if min_rating is not None:
        results = [r for r in results if r["rating"] >= min_rating]
    if max_delivery_time is not None:
        results = [r for r in results if r["deliveryTime"] <= max_delivery_time]
    return results


def create_restaurant(new_restaurant: RestaurantCreate) -> Restaurant:
    """Store a new restaurant under the next free id (ids are never client-chosen)."""
    return Restaurant(**restaurant_repositories.add_restaurant(new_restaurant.model_dump()))


def update_restaurant(restaurant_id: int, changes: dict) -> dict:
    """Apply the provided fields to a restaurant. Raises RestaurantNotFound."""
    restaurant = restaurant_repositories.update_restaurant(restaurant_id, changes)
    if restaurant is None:
        raise RestaurantNotFound(f"Restaurant {restaurant_id} not found")
    return restaurant

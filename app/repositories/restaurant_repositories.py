from app.repositories.json_storage import DATA_DIR, JsonStore, next_id

RESTAURANTS_FILE = DATA_DIR / "restaurants.json"
_store = JsonStore(indent=4)


# File paths are resolved at call time so tests can point RESTAURANTS_FILE at a temp copy
def read_restaurants_file(file_path=None) -> list[dict]:
    return _store.read(file_path or RESTAURANTS_FILE)


def write_restaurants_file(data, file_path=None):
    _store.write(data, file_path or RESTAURANTS_FILE)


def get_restaurant(restaurant_id: int) -> dict | None:
    return next((r for r in read_restaurants_file() if r["id"] == restaurant_id), None)


def add_restaurant(restaurant_data: dict) -> dict:
    with _store.lock:
        restaurants = read_restaurants_file()
        restaurant = {"id": next_id(restaurants), **restaurant_data}
        restaurants.append(restaurant)
        write_restaurants_file(restaurants)
        return restaurant


def update_restaurant(restaurant_id: int, changes: dict) -> dict | None:
    with _store.lock:
        restaurants = read_restaurants_file()
        for restaurant in restaurants:
            if restaurant["id"] == restaurant_id:
                restaurant.update(changes)
                write_restaurants_file(restaurants)
                return restaurant
    return None

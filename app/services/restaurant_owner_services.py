from app.schemas.user import RestaurantOwner


def load_restaurant_owner(record: dict) -> RestaurantOwner:
    return RestaurantOwner.model_validate(record)

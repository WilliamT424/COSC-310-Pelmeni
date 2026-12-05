from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.dependencies.dependencies import require_restaurant_ownership, require_role
from app.schemas.menu import Menu, MenuItem, MenuItemCreate, MenuItemUpdate
from app.schemas.restaurant import Restaurant, RestaurantCreate, RestaurantUpdate
from app.services import menu_services, restaurant_services

router = APIRouter(prefix="/restaurants", tags=["Restaurants and menus"])


@router.get("")
def get_restaurants():
    return {"restaurants": restaurant_services.list_restaurants()}


@router.get(
    "/search",
    summary="Search and filter restaurants",
    description="Returns restaurants matching all provided filters. With no filters, returns every restaurant. "
                "An empty result is returned as an empty list with status 200.",
    responses={422: {"description": "Invalid filter value (e.g. non-numeric or negative)"}},
)
def search_restaurants(
    name: Optional[str] = Query(None, description="Case-insensitive substring of the restaurant name"),
    cuisine: Optional[str] = Query(None, description="Case-insensitive substring of the cuisine"),
    min_rating: Optional[float] = Query(None, ge=0, le=5, description="Minimum rating (0-5)"),
    max_delivery_time: Optional[int] = Query(None, ge=0, description="Maximum delivery time in minutes"),
):
    return {"restaurants": restaurant_services.search_restaurants(name, cuisine, min_rating, max_delivery_time)}


@router.get("/{restaurant_id}", responses={404: {"description": "Restaurant not found"}})
def restaurant_details(restaurant_id: int):
    return restaurant_services.require_restaurant(restaurant_id)


@router.get("/{restaurant_id}/menus", response_model=list[Menu],
            responses={404: {"description": "Restaurant not found"}})
def get_restaurant_menus(restaurant_id: int):
    restaurant_services.require_restaurant(restaurant_id)
    return menu_services.list_menus_for_restaurant(restaurant_id)


@router.get(
    "/{restaurant_id}/menus/{menu_id}/items",
    response_model=list[MenuItem],
    summary="List menu items",
    description="Returns every item on the given menu of the given restaurant.",
    responses={404: {"description": "Menu not found for this restaurant"}},
)
def get_menu_items(restaurant_id: int, menu_id: int):
    items = menu_services.list_menu_items(restaurant_id, menu_id)
    if items is None:
        raise menu_services.MenuNotFound("Menu not found")
    return items


@router.get(
    "/{restaurant_id}/menus/{menu_id}/items/{item_id}",
    response_model=MenuItem,
    summary="Get a menu item",
    description="Returns a single item from the given menu of the given restaurant.",
    responses={404: {"description": "Menu or menu item not found"}},
)
def get_single_menu_item(restaurant_id: int, menu_id: int, item_id: int):
    item = menu_services.get_menu_item(restaurant_id, menu_id, item_id)
    if item is None:
        raise menu_services.MenuItemNotFound("Menu item not found")
    return item


@router.post(
    "",
    status_code=201,
    response_model=Restaurant,
    summary="Create a restaurant",
    description="Creates a restaurant and persists it. The id is assigned by the server.",
    dependencies=[Depends(require_role("admin"))],
    responses={422: {"description": "Invalid restaurant data (missing field, rating outside 0-5, "
                                    "negative delivery time, empty name or cuisine)"}},
)
def create_restaurant(new_restaurant: RestaurantCreate):
    return restaurant_services.create_restaurant(new_restaurant)


@router.patch(
    "/{restaurant_id}",
    response_model=Restaurant,
    summary="Update a restaurant",
    description="Updates only the provided fields of an existing restaurant. "
                "The id cannot be changed and provided fields cannot be null.",
    dependencies=[Depends(require_restaurant_ownership)],
    responses={404: {"description": "Restaurant not found"}, 422: {"description": "Invalid restaurant data"}},
)
def update_restaurant(restaurant_id: int, updates: RestaurantUpdate):
    return restaurant_services.update_restaurant(restaurant_id, updates.model_dump(exclude_unset=True))


@router.post(
    "/{restaurant_id}/menus/{menu_id}/items",
    status_code=201,
    response_model=MenuItem,
    summary="Add a menu item",
    description="Adds a new item to the given menu. The item id is assigned by the server.",
    dependencies=[Depends(require_restaurant_ownership)],
    responses={404: {"description": "Menu not found for this restaurant"}, 422: {"description": "Invalid item data"}},
)
def add_item_to_menu(restaurant_id: int, menu_id: int, new_item: MenuItemCreate):
    return menu_services.add_menu_item(restaurant_id, menu_id, new_item)


@router.patch(
    "/{restaurant_id}/menus/{menu_id}/items/{item_id}",
    response_model=MenuItem,
    summary="Update a menu item",
    description="Updates only the provided fields of an existing menu item.",
    dependencies=[Depends(require_restaurant_ownership)],
    responses={404: {"description": "Menu or menu item not found"}, 422: {"description": "Invalid item data"}},
)
def update_item_in_menu(restaurant_id: int, menu_id: int, item_id: int, updates: MenuItemUpdate):
    return menu_services.update_menu_item(restaurant_id, menu_id, item_id, updates)


@router.delete(
    "/{restaurant_id}/menus/{menu_id}/items/{item_id}",
    response_model=MenuItem,
    summary="Delete a menu item",
    description="Deletes an item from the given menu.",
    dependencies=[Depends(require_restaurant_ownership)],
    responses={404: {"description": "Menu or menu item not found"}},
)
def delete_item_from_menu(restaurant_id: int, menu_id: int, item_id: int):
    return menu_services.delete_menu_item(restaurant_id, menu_id, item_id)


from app.errors import NotFoundError
from app.repositories import menu_repositories
from app.schemas.menu import MenuItemCreate, MenuItemUpdate


class MenuNotFound(NotFoundError):
    pass


class MenuItemNotFound(NotFoundError):
    pass


def list_menus_for_restaurant(restaurant_id: int) -> list[dict]:
    return menu_repositories.list_menus(restaurant_id)


def list_menu_items(restaurant_id: int, menu_id: int) -> list[dict] | None:
    """Items of one menu belonging to a restaurant, or None if that menu doesn't exist."""
    menu = menu_repositories.get_menu(restaurant_id, menu_id)
    return menu["items"] if menu is not None else None


def get_menu_item(restaurant_id: int, menu_id: int, item_id: int) -> dict | None:
    """A single item from a restaurant's menu, or None if the menu or item doesn't exist."""
    items = list_menu_items(restaurant_id, menu_id) or []
    return next((item for item in items if item["id"] == item_id), None)


def add_menu_item(restaurant_id: int, menu_id: int, new_item: MenuItemCreate) -> dict:
    item = menu_repositories.add_item(restaurant_id, menu_id, new_item.model_dump())
    if item is None:
        raise MenuNotFound("Menu not found")
    return item


def update_menu_item(restaurant_id: int, menu_id: int, item_id: int, updates: MenuItemUpdate) -> dict:
    changes = updates.model_dump(exclude_unset=True)
    item = menu_repositories.update_item(restaurant_id, menu_id, item_id, changes)
    if item is None:
        raise MenuItemNotFound("Menu item not found")
    return item

def delete_menu_item(restaurant_id: int, menu_id: int, item_id: int) -> dict:
    item = menu_repositories.delete_item(restaurant_id, menu_id, item_id)
    if item is None:
        raise MenuItemNotFound("Menu item not found")
    return item

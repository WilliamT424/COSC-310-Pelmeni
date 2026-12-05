from app.repositories.json_storage import DATA_DIR, JsonStore, next_id

MENUS_FILE = DATA_DIR / "menus.json"
_store = JsonStore()


# File paths are resolved at call time so tests can point MENUS_FILE at a temp copy
def read_menus_file(file_path=None) -> list[dict]:
    return _store.read(file_path or MENUS_FILE)


def write_menus_file(data, file_path=None):
    _store.write(data, file_path or MENUS_FILE)


def list_menus(restaurant_id: int) -> list[dict]:
    return [menu for menu in read_menus_file() if menu["restaurant_id"] == restaurant_id]


def _find_menu(menus: list[dict], restaurant_id: int, menu_id: int) -> dict | None:
    for menu in menus:
        if menu["restaurant_id"] == restaurant_id and menu["id"] == menu_id:
            return menu
    return None


def get_menu(restaurant_id: int, menu_id: int) -> dict | None:
    return _find_menu(read_menus_file(), restaurant_id, menu_id)


def add_item(restaurant_id: int, menu_id: int, item_data: dict) -> dict | None:
    with _store.lock:
        menus = read_menus_file()
        menu = _find_menu(menus, restaurant_id, menu_id)
        if menu is None:
            return None
        item = {**item_data, "id": next_id(menu["items"])}
        menu["items"].append(item)
        write_menus_file(menus)
        return item


def update_item(restaurant_id: int, menu_id: int, item_id: int, changes: dict) -> dict | None:
    with _store.lock:
        menus = read_menus_file()
        menu = _find_menu(menus, restaurant_id, menu_id)
        if menu is None:
            return None
        for item in menu["items"]:
            if item["id"] == item_id:
                item.update(changes)
                write_menus_file(menus)
                return item
    return None


def delete_item(restaurant_id: int, menu_id: int, item_id: int) -> dict | None:
    with _store.lock:
        menus = read_menus_file()
        menu = _find_menu(menus, restaurant_id, menu_id)
        if menu is None:
            return None

        for index, item in enumerate(menu["items"]):
            if item["id"] == item_id:
                deleted_item = menu["items"].pop(index)
                write_menus_file(menus)
                return deleted_item

    return None


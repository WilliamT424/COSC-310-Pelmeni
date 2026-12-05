from decimal import Decimal
from app.repositories import order_repository


def get_revenue_by_restaurant():
    orders = order_repository.read_orders_file()
    revenue = {}
    for order in orders:
        if order["status"] != "delivered":
            continue

        restaurant_id = order["restaurant_id"]

        if restaurant_id not in revenue:
            revenue[restaurant_id] = {
                "restaurant_id": restaurant_id,
                "restaurant_name": order["restaurant_name"],
                "revenue": Decimal("0.00"),
            }

        revenue[restaurant_id]["revenue"] += Decimal(
            str(order["total"])
        )

    return sorted(
        revenue.values(),
        key=lambda restaurant: (-restaurant["revenue"], restaurant["restaurant_id"])
    )


def get_most_ordered_items():
    orders = order_repository.read_orders_file()
    items = {}

    for order in orders:
        if order["status"] == "cancelled":
            continue

        for item in order["items"]:
            key = (order["restaurant_id"], item["menu_id"], item["menu_item_id"])

            if key not in items:
                items[key] = {"restaurant_id": order["restaurant_id"],
                              "menu_id": item["menu_id"],
                              "menu_item_id": item["menu_item_id"],
                              "name": item["name"],
                              "quantity_ordered": 0
                              }

            items[key]["quantity_ordered"] += item["quantity"]

    return sorted(
        items.values(),
        key=lambda item: (
            -item["quantity_ordered"],
            item["name"].lower(),
            item["restaurant_id"],
            item["menu_id"],
            item["menu_item_id"]
        )
    )


def get_order_counts_by_status():
    orders = order_repository.read_orders_file()
    counts = {}

    for order in orders:
        status = order["status"]

        if status not in counts:
            counts[status] = 0

        counts[status] += 1

    return dict(sorted(counts.items()))

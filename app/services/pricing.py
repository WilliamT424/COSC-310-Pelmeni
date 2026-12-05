def calculate_totals(items: list[dict]) -> dict:
    """Subtotal and total of cart or order lines, shared by the cart and checkout."""
    subtotal = round(sum(item["price"] * item["quantity"] for item in items), 2)
    return {"subtotal": subtotal, "total": subtotal}

from fastapi import APIRouter, Depends

from app.dependencies.dependencies import require_role
from app.schemas.reporting import MostOrderedItemsReport, OrderStatusReport, RevenueReport
from app.services import reporting_services

router = APIRouter(prefix="/reports", tags=["Reporting"])

# Restaurant owners see reports for their own restaurant only
require_reporter = require_role("admin", "restaurant-owner")


@router.get("/revenue-by-restaurant", response_model=RevenueReport, summary="Revenue by restaurant",
            description="Returns revenue from delivered orders.")
def revenue_by_restaurant(current_user: dict = Depends(require_reporter)):
    return {"revenue_by_restaurant": reporting_services.get_revenue_by_restaurant(current_user)}


@router.get("/most-ordered-items", response_model=MostOrderedItemsReport, summary="Most-ordered menu items",
            description="Returns menu items ranked by ordered quantity.")
def most_ordered_items(current_user: dict = Depends(require_reporter)):
    return {"most_ordered_items": reporting_services.get_most_ordered_items(current_user)}


@router.get("/orders-by-status", response_model=OrderStatusReport, summary="Order counts by status",
            description="Returns the number of orders in each status.")
def orders_by_status(current_user: dict = Depends(require_reporter)):
    return {"order_counts": reporting_services.get_order_counts_by_status(current_user)}

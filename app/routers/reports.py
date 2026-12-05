from fastapi import APIRouter

from app.schemas.reporting import MostOrderedItemsReport, OrderStatusReport, RevenueReport
from app.services import reporting_services

router = APIRouter(prefix="/reports", tags=["Reporting"])


@router.get("/revenue-by-restaurant", response_model=RevenueReport, summary="Revenue by restaurant",
            description="Returns revenue from delivered orders.")
def revenue_by_restaurant():
    return {"revenue_by_restaurant": reporting_services.get_revenue_by_restaurant()}


@router.get("/most-ordered-items", response_model=MostOrderedItemsReport, summary="Most-ordered menu items",
            description="Returns menu items ranked by ordered quantity.")
def most_ordered_items():
    return {"most_ordered_items": reporting_services.get_most_ordered_items()}


@router.get("/orders-by-status", response_model=OrderStatusReport, summary="Order counts by status",
            description="Returns the number of orders in each status.")
def orders_by_status():
    return {"order_counts": reporting_services.get_order_counts_by_status()}

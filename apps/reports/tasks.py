from celery import shared_task
from django.db.models import Sum
from django.utils import timezone
from datetime import timedelta
import logging

from .models import DailyReport
from apps.orders.models import Order
from apps.inventory.models import StockMovement

logger = logging.getLogger(__name__)


@shared_task
def generate_daily_report():
    """
    Generate daily business report.
    Runs at 2:30 AM to capture previous business day (2PM to 2AM).
    """
    # Yesterday's business date
    yesterday = (timezone.now() - timedelta(days=1)).date()

    # Check if report already exists
    if DailyReport.objects.filter(business_date=yesterday).exists():
        logger.info(f'Report for {yesterday} already exists')
        return f'Report for {yesterday} already exists'

    # Get completed and ready orders for yesterday
    orders = Order.objects.filter(
        business_date=yesterday,
        status__in=[Order.Status.COMPLETED, Order.Status.READY]
    )

    # Calculate totals
    total_sales = orders.aggregate(total=Sum('total_amount'))['total'] or 0
    total_orders = orders.count()

    # Get items sold breakdown
    items_sold = {}
    for order in orders.prefetch_related('items__menu_item'):
        for item in order.items.all():
            item_name = item.menu_item.name
            if item_name not in items_sold:
                items_sold[item_name] = 0
            items_sold[item_name] += item.quantity

    # Get inventory consumption for the day
    # Filter by order's business_date rather than movement created_at
    movements = StockMovement.objects.filter(
        reference_order__business_date=yesterday,
        movement_type=StockMovement.MovementType.SALE
    ).select_related('ingredient')

    inventory_consumed = {}
    for movement in movements:
        ingredient_name = movement.ingredient.name
        unit = movement.ingredient.get_unit_display()
        if ingredient_name not in inventory_consumed:
            inventory_consumed[ingredient_name] = {
                'quantity': 0,
                'unit': unit
            }
        inventory_consumed[ingredient_name]['quantity'] += abs(float(movement.quantity_changed))

    # Create report
    report = DailyReport.objects.create(
        business_date=yesterday,
        total_sales=total_sales,
        total_orders=total_orders,
        items_sold=items_sold,
        inventory_consumed=inventory_consumed
    )

    logger.info(
        f'Generated report for {yesterday}: '
        f'${total_sales} revenue, {total_orders} orders'
    )

    return report.id

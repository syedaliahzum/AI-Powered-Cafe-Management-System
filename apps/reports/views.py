from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db.models import Sum, Count
from datetime import timedelta, datetime
from drf_spectacular.utils import extend_schema, OpenApiParameter
from drf_spectacular.types import OpenApiTypes
from decimal import Decimal

from .models import DailyReport
from .serializers import DailyReportSerializer, HistoricReportSerializer
from apps.orders.models import Order, OrderItem, get_business_date
from apps.inventory.models import StockMovement
from apps.authentication.permissions import IsAdminOrManager
from apps.authentication.utils import success_response
from apps.authentication.pagination import StandardResultsPagination


@extend_schema(tags=['Reports'])
class DailyReportListView(generics.ListAPIView):
    """
    List all daily reports.
    Admin and Manager only.

    Query parameters:
        - page: Page number for pagination
        - page_size: Number of items per page (max 100)
    """
    permission_classes = [IsAdminOrManager]
    serializer_class = DailyReportSerializer
    queryset = DailyReport.objects.all().order_by('-business_date')


@extend_schema(tags=['Reports'])
class TodayReportView(APIView):
    """
    Get today's business summary (real-time, not from DailyReport).
    """
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        try:
            today = get_business_date()
        except Exception:
            # If restaurant is closed, show yesterday's date
            today = (timezone.now() - timedelta(days=1)).date()

        # Exclude cancelled orders from all counts and sales
        orders = Order.objects.filter(business_date=today).exclude(status=Order.Status.CANCELLED)

        completed_orders = orders.filter(status=Order.Status.COMPLETED)
        settled_orders = orders.filter(status=Order.Status.SETTLED)

        # Total sales includes both completed and settled orders
        revenue_orders = orders.filter(status__in=[Order.Status.COMPLETED, Order.Status.SETTLED])

        data = {
            'business_date': today,
            'total_orders': orders.count(),
            'completed_orders': completed_orders.count(),
            'pending_orders': orders.filter(status=Order.Status.PENDING).count(),
            'preparing_orders': orders.filter(status=Order.Status.PREPARING).count(),
            'settled_orders': settled_orders.count(),
            'cancelled_orders': Order.objects.filter(business_date=today, status=Order.Status.CANCELLED).count(),
            'total_sales': revenue_orders.aggregate(total=Sum('net_sale'))['total'] or 0,
            'last_updated': timezone.now()
        }

        return success_response(data=data)


@extend_schema(tags=['Reports'])
class SalesSummaryView(APIView):
    """
    Quick sales summary for current business day.
    """
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        try:
            today = get_business_date()
        except Exception:
            today = (timezone.now() - timedelta(days=1)).date()

        orders = Order.objects.filter(
            business_date=today,
            status__in=[Order.Status.COMPLETED, Order.Status.READY, Order.Status.SETTLED]
        )

        # Get payment mode breakdown
        cash_sales = orders.filter(payment_mode=Order.PaymentMode.CASH).aggregate(
            total=Sum('net_sale')
        )['total'] or 0

        card_sales = orders.filter(payment_mode=Order.PaymentMode.CARD).aggregate(
            total=Sum('net_sale')
        )['total'] or 0

        online_sales = orders.filter(payment_mode=Order.PaymentMode.ONLINE).aggregate(
            total=Sum('net_sale')
        )['total'] or 0

        data = {
            'business_date': today,
            'total_sales': cash_sales + card_sales + online_sales,
            'cash_sales': cash_sales,
            'card_sales': card_sales,
            'online_sales': online_sales,
            'total_orders': orders.count(),
        }

        return success_response(data=data)


@extend_schema(tags=['Reports'])
class ConsumptionReportView(APIView):
    """
    Today's ingredient consumption.
    """
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        try:
            today = get_business_date()
        except Exception:
            today = (timezone.now() - timedelta(days=1)).date()

        movements = StockMovement.objects.filter(
            created_at__date=today,
            movement_type=StockMovement.MovementType.SALE
        ).select_related('ingredient')

        consumption_data = {}
        for movement in movements:
            ingredient_name = movement.ingredient.name
            if ingredient_name not in consumption_data:
                consumption_data[ingredient_name] = {
                    'ingredient': ingredient_name,
                    'unit': movement.ingredient.get_unit_display(),
                    'quantity_used': 0
                }
            consumption_data[ingredient_name]['quantity_used'] += abs(float(movement.quantity_changed))

        data = {
            'business_date': today,
            'consumption': list(consumption_data.values())
        }

        return success_response(data=data)


@extend_schema(
    tags=['Reports'],
    summary='Get historic reports with date range',
    description='''
    Get historical daily reports with payment breakdown.

    Returns data for each business day including:
    - total_orders: Number of completed orders
    - total_sales: Total revenue
    - payment_modes: Breakdown by payment method (cash, card)
    - consumption: Ingredients used that day

    **Query Parameters:**
    - `from_date`: Start date (YYYY-MM-DD)
    - `to_date`: End date (YYYY-MM-DD)
    - `page`: Page number
    - `page_size`: Items per page (default 20, max 100)
    ''',
    parameters=[
        OpenApiParameter(
            name='from_date',
            type=OpenApiTypes.DATE,
            location=OpenApiParameter.QUERY,
            description='Start date (YYYY-MM-DD)',
            required=False
        ),
        OpenApiParameter(
            name='to_date',
            type=OpenApiTypes.DATE,
            location=OpenApiParameter.QUERY,
            description='End date (YYYY-MM-DD)',
            required=False
        ),
    ]
)
class HistoricReportView(APIView):
    """
    Get historic daily reports with date range filtering.
    Includes payment method breakdown calculated from orders.
    """
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        # Parse date range
        from_date_str = request.query_params.get('from_date')
        to_date_str = request.query_params.get('to_date')

        # Default: last 30 days
        to_date = timezone.now().date()
        from_date = to_date - timedelta(days=30)

        if from_date_str:
            try:
                from_date = datetime.strptime(from_date_str, '%Y-%m-%d').date()
            except ValueError:
                return success_response(
                    data={},
                    message='Invalid from_date format. Use YYYY-MM-DD',
                    status_code=400
                )

        if to_date_str:
            try:
                to_date = datetime.strptime(to_date_str, '%Y-%m-%d').date()
            except ValueError:
                return success_response(
                    data={},
                    message='Invalid to_date format. Use YYYY-MM-DD',
                    status_code=400
                )

        if from_date > to_date:
            return success_response(
                data={},
                message='from_date cannot be after to_date',
                status_code=400
            )

        # Pagination
        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 20)), 100)

        # Get all dates in range
        all_dates = []
        current_date = to_date
        while current_date >= from_date:
            all_dates.append(current_date)
            current_date -= timedelta(days=1)

        total_count = len(all_dates)
        total_pages = (total_count + page_size - 1) // page_size

        # Paginate dates
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paginated_dates = all_dates[start_idx:end_idx]

        # Build report for each date
        reports = []
        for date in paginated_dates:
            # Get orders for this date
            orders = Order.objects.filter(
                business_date=date,
                status__in=[Order.Status.COMPLETED, Order.Status.SETTLED]
            )

            # Calculate totals
            total_orders = orders.count()
            total_sales = orders.aggregate(total=Sum('net_sale'))['total'] or Decimal('0.00')

            # Payment breakdown
            payment_modes = {}
            for mode in Order.PaymentMode:
                mode_total = orders.filter(payment_mode=mode.value).aggregate(
                    total=Sum('net_sale')
                )['total'] or Decimal('0.00')
                payment_modes[mode.value.lower()] = float(mode_total)

            # Consumption (from stock movements)
            movements = StockMovement.objects.filter(
                created_at__date=date,
                movement_type=StockMovement.MovementType.SALE
            ).select_related('ingredient')

            consumption = {}
            for movement in movements:
                name = movement.ingredient.name
                if name not in consumption:
                    consumption[name] = {
                        'ingredient': name,
                        'unit': movement.ingredient.get_unit_display(),
                        'quantity_used': 0
                    }
                consumption[name]['quantity_used'] += abs(float(movement.quantity_changed))

            reports.append({
                'date': date,
                'total_orders': total_orders,
                'total_sales': float(total_sales),
                'payment_modes': payment_modes,
                'consumption': list(consumption.values())
            })

        response_data = {
            'count': total_count,
            'total_pages': total_pages,
            'current_page': page,
            'page_size': page_size,
            'from_date': from_date,
            'to_date': to_date,
            'results': reports
        }

        return success_response(data=response_data)

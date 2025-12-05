from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import Order, OrderItem
from .serializers import (
    OrderSerializer,
    CreateOrderSerializer,
    UpdateOrderStatusSerializer,
    UpdateOrderItemSerializer,
    OrderItemSerializer,
    AddOrderItemsSerializer
)
from apps.authentication.permissions import IsAdminUser
from apps.authentication.utils import success_response


@extend_schema_view(
    list=extend_schema(tags=['Orders']),
    create=extend_schema(tags=['Orders'])
)
class OrderListCreateView(generics.ListCreateAPIView):
    """
    List all orders or create a new order.

    Query parameters:
        - status: Filter by order status (PENDING, PREPARING, READY, COMPLETED, CANCELLED)
        - business_date: Filter by business date (YYYY-MM-DD)
        - table_number: Filter by table number
        - search: Search by order number or table number
        - page: Page number for pagination
        - page_size: Number of items per page (max 100)
    """
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Order.objects.select_related('created_by').prefetch_related('items__menu_item').all()

        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        # Filter by business date
        business_date = self.request.query_params.get('business_date')
        if business_date:
            queryset = queryset.filter(business_date=business_date)

        # Filter by table number
        table_number = self.request.query_params.get('table_number')
        if table_number:
            queryset = queryset.filter(table_number=table_number)

        # Search by order number or table number
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(order_number__icontains=search) | Q(table_number__icontains=search)
            )

        return queryset.order_by('-created_at')

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CreateOrderSerializer
        return OrderSerializer

    def create(self, request, *args, **kwargs):
        """Create a new order with inventory deduction"""
        serializer = self.get_serializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        order = serializer.save()

        return success_response(
            data=OrderSerializer(order).data,
            message='Order created successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema(tags=['Orders'])
class OrderDetailView(generics.RetrieveAPIView):
    """
    Retrieve order details.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer
    queryset = Order.objects.select_related('created_by').prefetch_related('items__menu_item').all()

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return success_response(data=serializer.data)


@extend_schema(tags=['Orders'])
class UpdateOrderStatusView(APIView):
    """
    Update order status.
    All authenticated users can update to PREPARING/READY/COMPLETED.
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return success_response(
                data={},
                message='Order not found',
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = UpdateOrderStatusSerializer(
            data=request.data,
            context={'request': request, 'order': order}
        )
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data['status']
        order.status = new_status

        # Auto-payment logic: When status becomes SETTLED, auto-set paid = net_sale
        # SETTLED means order was given and payment is done
        if new_status == Order.Status.SETTLED:
            order.paid = order.net_sale
            order.cashback = 0  # No cashback when exactly paid
            order.save(update_fields=['status', 'paid', 'cashback', 'updated_at'])
        else:
            order.save(update_fields=['status', 'updated_at'])

        return success_response(
            data=OrderSerializer(order).data,
            message='Order status updated successfully'
        )


@extend_schema(tags=['Orders'])
class CancelOrderView(APIView):
    """
    Cancel an order (Admin only).
    Requires password confirmation.
    """
    permission_classes = [IsAdminUser]

    def delete(self, request, pk):
        password = request.data.get('password')
        if not password:
            return success_response(
                data={},
                message='Password confirmation required',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # Verify admin password
        if not request.user.check_password(password):
            return success_response(
                data={},
                message='Invalid password',
                status_code=status.HTTP_403_FORBIDDEN
            )

        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return success_response(
                data={},
                message='Order not found',
                status_code=status.HTTP_404_NOT_FOUND
            )

        if order.status == Order.Status.CANCELLED:
            return success_response(
                data={},
                message='Order is already cancelled',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # Import here to avoid circular imports
        from apps.inventory.models import StockMovement, Ingredient
        from django.db import transaction

        with transaction.atomic():
            # Reverse inventory deductions - restore stock
            stock_movements = StockMovement.objects.filter(
                reference_order=order,
                movement_type=StockMovement.MovementType.SALE
            ).select_related('ingredient')

            for movement in stock_movements:
                # Reverse the deduction by adding back the quantity
                ingredient = movement.ingredient
                quantity_to_restore = abs(movement.quantity_changed)
                ingredient.current_stock += quantity_to_restore
                ingredient.save(update_fields=['current_stock', 'updated_at'])

                # Create reversal stock movement record for audit
                StockMovement.objects.create(
                    ingredient=ingredient,
                    quantity_changed=quantity_to_restore,
                    movement_type=StockMovement.MovementType.ADJUSTMENT,
                    reference_order=order,
                    performed_by=request.user,
                    notes=f'Cancelled order {order.order_number} - inventory restored'
                )

            # Mark as cancelled
            order.status = Order.Status.CANCELLED
            order.save(update_fields=['status', 'updated_at'])

        return success_response(
            data=OrderSerializer(order).data,
            message='Order cancelled successfully. Inventory has been restored.'
        )


@extend_schema(
    tags=['Orders'],
    summary='Update order item',
    description='''
    Update an existing order item's quantity, unit_price, or notes.

    **Important:**
    - Automatically recalculates order totals (gross_sale, net_sale, etc.)
    - Cannot update items in CANCELLED or SETTLED orders
    - Validates positive quantity and non-negative price

    **Request Body:**
    - `quantity` (optional): New quantity (must be > 0)
    - `unit_price` (optional): New unit price (must be >= 0)
    - `notes` (optional): Updated notes

    All fields are optional - you can update any combination.
    ''',
    request=UpdateOrderItemSerializer,
    responses={
        200: OrderItemSerializer,
        400: {'description': 'Invalid data or order in CANCELLED/SETTLED state'},
        404: {'description': 'Order item not found'}
    }
)
class UpdateOrderItemView(APIView):
    """
    Update an order item (quantity, unit_price, notes).
    Automatically recalculates order totals.
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            order_item = OrderItem.objects.select_related('order').get(pk=pk)
        except OrderItem.DoesNotExist:
            return success_response(
                data={},
                message='Order item not found',
                status_code=status.HTTP_404_NOT_FOUND
            )

        # Cannot update items in cancelled or settled orders
        if order_item.order.status == Order.Status.CANCELLED:
            return success_response(
                data={},
                message='Cannot update items in cancelled orders',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        if order_item.order.status == Order.Status.SETTLED:
            return success_response(
                data={},
                message='Cannot update items in settled orders (payment completed)',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = UpdateOrderItemSerializer(
            order_item,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return success_response(
            data=OrderItemSerializer(order_item).data,
            message='Order item updated successfully'
        )


@extend_schema(
    tags=['Orders'],
    summary='Add items to existing order',
    description='''
    Add new menu items to an existing order. Useful for merging multiple orders from same table/customer.

    **Use Case:**
    - Multiple orders from same table number should be merged into single order
    - Customer wants to add more items to their pending order

    **Important:**
    - Validates ingredient availability before adding
    - Automatically recalculates order totals (gross_sale, net_sale, etc.)
    - Deducts inventory automatically via signals
    - Cannot add items to CANCELLED or SETTLED orders

    **Request Body:**
    ```json
    {
        "items": [
            {
                "menu_item_id": 1,
                "quantity": 2,
                "unit_price": 15.50,  // optional, uses menu item price if not provided
                "notes": "Extra spicy"  // optional
            }
        ]
    }
    ```

    **Response:** Returns updated order with all items including newly added ones.
    ''',
    request=AddOrderItemsSerializer,
    responses={
        200: OrderSerializer,
        400: {'description': 'Invalid data, insufficient stock, or order in CANCELLED/SETTLED state'},
        404: {'description': 'Order not found'}
    }
)
class AddOrderItemsView(APIView):
    """
    Add new items to an existing order.
    Used for merging orders from same table/customer.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            order = Order.objects.select_related('created_by').prefetch_related('items__menu_item').get(pk=pk)
        except Order.DoesNotExist:
            return success_response(
                data={},
                message='Order not found',
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = AddOrderItemsSerializer(
            data=request.data,
            context={'request': request, 'order': order}
        )
        serializer.is_valid(raise_exception=True)
        order = serializer.save()

        return success_response(
            data=OrderSerializer(order).data,
            message='Items added to order successfully'
        )

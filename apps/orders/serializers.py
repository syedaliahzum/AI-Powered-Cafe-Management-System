from rest_framework import serializers
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError

from .models import Order, OrderItem, get_business_date
from apps.menu.models import MenuItem


class OrderItemSerializer(serializers.ModelSerializer):
    """Serializer for OrderItem"""
    menu_item_name = serializers.CharField(source='menu_item.name', read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            'id', 'menu_item', 'menu_item_name', 'quantity',
            'unit_price', 'total_price', 'notes'
        ]
        read_only_fields = ['total_price']


class UpdateOrderItemSerializer(serializers.ModelSerializer):
    """Serializer for updating order items (quantity, unit_price, notes)"""

    class Meta:
        model = OrderItem
        fields = ['quantity', 'unit_price', 'notes']

    def validate_quantity(self, value):
        """Ensure quantity is positive"""
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than 0")
        return value

    def validate_unit_price(self, value):
        """Ensure unit_price is positive"""
        if value < 0:
            raise serializers.ValidationError("Unit price cannot be negative")
        return value

    def update(self, instance, validated_data):
        """Update order item and recalculate order totals"""
        instance.quantity = validated_data.get('quantity', instance.quantity)
        instance.unit_price = validated_data.get('unit_price', instance.unit_price)
        instance.notes = validated_data.get('notes', instance.notes)
        instance.save()

        # Refresh order to clear cached items queryset
        instance.order.refresh_from_db()

        # Recalculate order financials after item update
        instance.order.calculate_total()

        return instance


class OrderSerializer(serializers.ModelSerializer):
    """Serializer for Order with items - used for responses"""
    items = OrderItemSerializer(many=True, read_only=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_mode_display = serializers.CharField(source='get_payment_mode_display', read_only=True)
    order_type_display = serializers.CharField(source='get_order_type_display', read_only=True)
    discount_type_display = serializers.CharField(source='get_discount_type_display', read_only=True)
    tax_type_display = serializers.CharField(source='get_tax_type_display', read_only=True)

    class Meta:
        model = Order
        fields = [
            # Identification
            'id', 'order_number',
            # Staff and location
            'staff_name', 'created_by', 'created_by_username',
            'floor_no', 'table_no',
            # Order type and status
            'order_type', 'order_type_display',
            'status', 'status_display',
            # Financial fields
            'gross_sale', 'discount', 'discount_type', 'discount_type_display',
            'tax', 'tax_type', 'tax_type_display',
            'service_charges', 'net_sale',
            # Payment
            'payment_mode', 'payment_mode_display',
            'paid', 'cashback',
            # Customer and flags
            'phone', 'is_deal', 'is_offer',
            # Metadata
            'business_date', 'notes', 'items',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'order_number', 'gross_sale', 'net_sale', 'cashback',
            'business_date', 'created_at', 'updated_at'
        ]


class CreateOrderItemSerializer(serializers.Serializer):
    """Serializer for creating order items"""
    menu_item_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    unit_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        help_text='Custom unit price (optional). If not provided, uses menu item price.'
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class CreateOrderSerializer(serializers.Serializer):
    """
    Serializer for creating orders with automatic inventory deduction.
    Validates ingredient availability before creating order.
    """
    # Staff and location
    staff_name = serializers.CharField(required=False, allow_blank=True, default='')
    floor_no = serializers.IntegerField(required=False, default=1, min_value=1)
    table_no = serializers.IntegerField(required=False, allow_null=True)

    # Order type
    order_type = serializers.ChoiceField(
        choices=Order.OrderType.choices,
        default=Order.OrderType.DINE_IN,
        required=False
    )

    # Status
    status = serializers.ChoiceField(
        choices=Order.Status.choices,
        default=Order.Status.PENDING,
        required=False,
        help_text='Initial order status. Defaults to PENDING.'
    )

    # Financial fields - discount
    discount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        default=0
    )
    discount_type = serializers.ChoiceField(
        choices=Order.DiscountType.choices,
        default=Order.DiscountType.FLAT,
        required=False
    )

    # Financial fields - tax
    tax = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        help_text='Tax value. If null, uses default (CARD=5%, CASH/ONLINE=15%)'
    )
    tax_type = serializers.ChoiceField(
        choices=Order.DiscountType.choices,
        default=Order.DiscountType.PERCENTAGE,
        required=False
    )

    # Financial fields - service charges
    service_charges = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        default=5.00,
        help_text='Service charges percentage (default 5%)'
    )

    # Payment
    payment_mode = serializers.ChoiceField(
        choices=Order.PaymentMode.choices,
        default=Order.PaymentMode.CASH,
        required=False
    )
    paid = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        default=0,
        help_text='Amount paid. If > 0, status auto-sets to SETTLED'
    )

    # Customer and flags
    phone = serializers.CharField(required=False, allow_blank=True, default='')
    is_deal = serializers.BooleanField(required=False, default=False)
    is_offer = serializers.BooleanField(required=False, default=False)

    # Notes and items
    notes = serializers.CharField(required=False, allow_blank=True)
    items = CreateOrderItemSerializer(many=True)

    def validate_items(self, items):
        """Validate that items list is not empty"""
        if not items:
            raise serializers.ValidationError("Order must contain at least one item")
        return items

    def validate(self, attrs):
        """Validate business hours and ingredient availability"""
        # Check business hours
        try:
            get_business_date()
        except DjangoValidationError as e:
            raise serializers.ValidationError(str(e))

        # Validate all menu items exist and check ingredient availability
        items = attrs['items']
        menu_items_data = []

        for item in items:
            try:
                menu_item = MenuItem.objects.get(id=item['menu_item_id'])
            except MenuItem.DoesNotExist:
                raise serializers.ValidationError(
                    f"Menu item with ID {item['menu_item_id']} not found"
                )

            if not menu_item.is_available:
                raise serializers.ValidationError(
                    f"{menu_item.name} is currently unavailable"
                )

            # Check ingredient availability
            is_available, missing = menu_item.check_ingredient_availability(item['quantity'])
            if not is_available:
                missing_details = ", ".join([
                    f"{m['ingredient']} (need {m['required']}, have {m['available']})"
                    for m in missing
                ])
                raise serializers.ValidationError(
                    f"Insufficient ingredients for {menu_item.name}: {missing_details}",
                    code='INSUFFICIENT_STOCK'
                )

            menu_items_data.append({
                'menu_item': menu_item,
                'quantity': item['quantity'],
                'unit_price': item.get('unit_price'),
                'notes': item.get('notes', '')
            })

        attrs['validated_items'] = menu_items_data
        return attrs

    def create(self, validated_data):
        """
        Create order with items in a single transaction.
        Inventory deduction happens automatically via signals.
        """
        user = self.context['request'].user
        items_data = validated_data.pop('validated_items')

        with transaction.atomic():
            # Create order with all provided fields
            order = Order.objects.create(
                # Staff and location
                staff_name=validated_data.get('staff_name', ''),
                floor_no=validated_data.get('floor_no', 1),
                table_no=validated_data.get('table_no'),
                # Order type and status
                order_type=validated_data.get('order_type', Order.OrderType.DINE_IN),
                status=validated_data.get('status', Order.Status.PENDING),
                # Discount
                discount=validated_data.get('discount', 0),
                discount_type=validated_data.get('discount_type', Order.DiscountType.FLAT),
                # Tax
                tax=validated_data.get('tax'),
                tax_type=validated_data.get('tax_type', Order.DiscountType.PERCENTAGE),
                # Service charges
                service_charges=validated_data.get('service_charges', 5.00),
                # Payment
                payment_mode=validated_data.get('payment_mode', Order.PaymentMode.CASH),
                paid=validated_data.get('paid', 0),
                # Customer and flags
                phone=validated_data.get('phone', ''),
                is_deal=validated_data.get('is_deal', False),
                is_offer=validated_data.get('is_offer', False),
                # Notes and user
                notes=validated_data.get('notes', ''),
                created_by=user
            )

            # Create order items
            for item_data in items_data:
                custom_price = item_data.get('unit_price')
                OrderItem.objects.create(
                    order=order,
                    menu_item=item_data['menu_item'],
                    quantity=item_data['quantity'],
                    unit_price=custom_price if custom_price is not None else item_data['menu_item'].price,
                    notes=item_data.get('notes', '')
                )

            # Calculate financials (gross_sale, net_sale, cashback, auto-settle if paid)
            order.calculate_total()

        return order


class AddOrderItemsSerializer(serializers.Serializer):
    """
    Serializer for adding new items to an existing order.
    Used for merging multiple orders from same table/customer.
    """
    items = CreateOrderItemSerializer(many=True)

    def validate_items(self, items):
        """Validate that items list is not empty"""
        if not items:
            raise serializers.ValidationError("Must provide at least one item to add")
        return items

    def validate(self, attrs):
        """Validate ingredient availability for all items"""
        items = attrs['items']
        order = self.context['order']

        # Cannot add items to cancelled or settled orders
        if order.status == Order.Status.CANCELLED:
            raise serializers.ValidationError("Cannot add items to cancelled orders")

        if order.status == Order.Status.SETTLED:
            raise serializers.ValidationError("Cannot add items to settled orders (payment completed)")

        # Validate all menu items exist and check ingredient availability
        menu_items_data = []

        for item in items:
            try:
                menu_item = MenuItem.objects.get(id=item['menu_item_id'])
            except MenuItem.DoesNotExist:
                raise serializers.ValidationError(
                    f"Menu item with ID {item['menu_item_id']} not found"
                )

            if not menu_item.is_available:
                raise serializers.ValidationError(
                    f"{menu_item.name} is currently unavailable"
                )

            # Check ingredient availability
            is_available, missing = menu_item.check_ingredient_availability(item['quantity'])
            if not is_available:
                missing_details = ", ".join([
                    f"{m['ingredient']} (need {m['required']}, have {m['available']})"
                    for m in missing
                ])
                raise serializers.ValidationError(
                    f"Insufficient ingredients for {menu_item.name}: {missing_details}",
                    code='INSUFFICIENT_STOCK'
                )

            menu_items_data.append({
                'menu_item': menu_item,
                'quantity': item['quantity'],
                'unit_price': item.get('unit_price'),
                'notes': item.get('notes', '')
            })

        attrs['validated_items'] = menu_items_data
        return attrs

    def create(self, validated_data):
        """Add new items to the existing order"""
        order = self.context['order']
        items_data = validated_data['validated_items']

        with transaction.atomic():
            # Create new order items
            for item_data in items_data:
                custom_price = item_data.get('unit_price')
                OrderItem.objects.create(
                    order=order,
                    menu_item=item_data['menu_item'],
                    quantity=item_data['quantity'],
                    unit_price=custom_price if custom_price is not None else item_data['menu_item'].price,
                    notes=item_data.get('notes', '')
                )

            # Refresh order to clear cached items queryset
            order.refresh_from_db()

            # Recalculate order totals with new items
            order.calculate_total()

        return order


class UpdateOrderStatusSerializer(serializers.Serializer):
    """Serializer for updating order status"""
    status = serializers.ChoiceField(choices=Order.Status.choices)

    def validate_status(self, value):
        """Validate status transition"""
        order = self.context['order']
        user = self.context['request'].user

        # Cannot change status of cancelled orders
        if order.status == Order.Status.CANCELLED:
            raise serializers.ValidationError("Cannot change status of cancelled order")

        # Cannot change status of SETTLED orders (payment completed)
        # Once SETTLED, only admin or manager can modify
        if order.status == Order.Status.SETTLED:
            if not (user.is_admin or user.role == 'MANAGER'):
                raise serializers.ValidationError("Cannot change status of settled orders. Payment has been completed.")

        # Allow admin and manager to update COMPLETED orders
        if order.status == Order.Status.COMPLETED:
            if not (user.is_admin or user.role == 'MANAGER'):
                raise serializers.ValidationError("Only admin or manager can change status of completed orders")

        return value

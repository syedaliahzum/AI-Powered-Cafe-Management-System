from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['total_price']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'order_number', 'table_no', 'floor_no', 'order_type',
        'status', 'gross_sale', 'net_sale', 'payment_mode',
        'business_date', 'created_at'
    ]
    list_filter = ['status', 'payment_mode', 'order_type', 'business_date']
    search_fields = ['order_number', 'staff_name', 'phone']
    readonly_fields = [
        'order_number', 'gross_sale', 'net_sale', 'cashback',
        'business_date', 'created_at', 'updated_at'
    ]
    inlines = [OrderItemInline]
    ordering = ['-created_at']

    fieldsets = (
        ('Order Info', {
            'fields': ('order_number', 'status', 'order_type', 'business_date')
        }),
        ('Staff & Location', {
            'fields': ('staff_name', 'created_by', 'floor_no', 'table_no')
        }),
        ('Financial - Gross', {
            'fields': ('gross_sale', 'discount', 'discount_type')
        }),
        ('Financial - Tax & Service', {
            'fields': ('tax', 'tax_type', 'service_charges')
        }),
        ('Financial - Net & Payment', {
            'fields': ('net_sale', 'payment_mode', 'paid', 'cashback')
        }),
        ('Customer & Flags', {
            'fields': ('phone', 'is_deal', 'is_offer')
        }),
        ('Notes & Timestamps', {
            'fields': ('notes', 'created_at', 'updated_at')
        }),
    )

    def has_delete_permission(self, request, obj=None):
        return request.user.is_admin if hasattr(request.user, 'is_admin') else request.user.is_superuser


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'menu_item', 'quantity', 'unit_price', 'total_price']
    list_filter = ['menu_item__category']
    search_fields = ['order__order_number', 'menu_item__name']
    readonly_fields = ['total_price']
    ordering = ['-created_at']

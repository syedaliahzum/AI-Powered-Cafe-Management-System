from django.db import models
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta
from decimal import Decimal
import uuid

from apps.menu.models import MenuItem


def get_business_date(timestamp=None):
    """
    Calculate business date based on operating hours.
    Business day: 2:00 PM to 2:00 AM next day
    Example: 3 PM Nov 6 to 1 AM Nov 7 = Nov 6 business day

    When ENFORCE_BUSINESS_HOURS is False (testing mode), still calculates
    the correct business date without validation.
    """
    if timestamp is None:
        timestamp = timezone.now()

    # Convert to local time (Asia/Karachi) for hour check
    local_time = timezone.localtime(timestamp)
    hour = local_time.hour

    if 14 <= hour <= 23:  # 2 PM to midnight
        return local_time.date()
    elif 0 <= hour < 2:  # Midnight to 2 AM
        return (local_time - timedelta(days=1)).date()
    else:  # 2 AM to 2 PM - CLOSED
        # In testing mode, return the previous day's business date
        if not getattr(settings, 'ENFORCE_BUSINESS_HOURS', True):
            return (local_time - timedelta(days=1)).date()
        raise ValidationError("Restaurant is closed (2 AM - 2 PM)")


class Order(models.Model):
    """
    Customer orders with automatic business date calculation.
    Supports dine-in and takeaway with comprehensive financial tracking.
    """

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PREPARING = 'PREPARING', 'Preparing'
        READY = 'READY', 'Ready'
        COMPLETED = 'COMPLETED', 'Completed'
        SETTLED = 'SETTLED', 'Settled'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class PaymentMode(models.TextChoices):
        CASH = 'CASH', 'Cash'
        CARD = 'CARD', 'Card'
        ONLINE = 'ONLINE', 'Online'

    class OrderType(models.TextChoices):
        DINE_IN = 'DINE_IN', 'Dine In'
        TAKEAWAY = 'TAKEAWAY', 'Takeaway'

    class DiscountType(models.TextChoices):
        FLAT = 'FLAT', 'Flat Amount'
        PERCENTAGE = 'PERCENTAGE', 'Percentage'

    # Order identification
    order_number = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        help_text='Auto-generated unique order number'
    )

    # Staff and location
    staff_name = models.CharField(
        max_length=100,
        blank=True,
        help_text='Name of the staff handling the order'
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders'
    )
    floor_no = models.PositiveIntegerField(
        default=1,
        help_text='Floor number'
    )
    table_no = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Table number'
    )

    # Order type and status
    order_type = models.CharField(
        max_length=20,
        choices=OrderType.choices,
        default=OrderType.DINE_IN
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    # Financial fields
    gross_sale = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Total before discounts, tax, and charges'
    )

    # Discount
    discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text='Discount value (flat amount or percentage based on discount_type)'
    )
    discount_type = models.CharField(
        max_length=20,
        choices=DiscountType.choices,
        default=DiscountType.FLAT,
        help_text='Whether discount is flat amount or percentage'
    )

    # Tax
    tax = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Tax value. If null, uses default (CARD=5%, CASH=15%)'
    )
    tax_type = models.CharField(
        max_length=20,
        choices=DiscountType.choices,
        default=DiscountType.PERCENTAGE,
        help_text='Whether tax is flat amount or percentage'
    )

    # Service charges
    service_charges = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('5.00'),
        help_text='Service charges percentage (default 5%)'
    )

    # Net sale (auto-calculated)
    net_sale = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Auto-calculated: gross - discount + tax + service charges'
    )

    # Payment
    payment_mode = models.CharField(
        max_length=10,
        choices=PaymentMode.choices,
        default=PaymentMode.CASH
    )
    paid = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Amount paid. If > 0, status auto-sets to SETTLED'
    )
    cashback = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Auto-calculated: paid - net_sale (if positive)'
    )

    # Customer info
    phone = models.CharField(
        max_length=20,
        blank=True,
        help_text='Customer phone number (optional)'
    )

    # Deal/Offer tracking
    is_deal = models.BooleanField(
        default=False,
        help_text='Whether this order contains deals'
    )
    is_offer = models.BooleanField(
        default=False,
        help_text='Whether this order has offers applied'
    )

    # Metadata
    business_date = models.DateField(
        help_text='Business day this order belongs to'
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'orders'
        verbose_name = 'Order'
        verbose_name_plural = 'Orders'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['business_date', '-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['order_type']),
            models.Index(fields=['payment_mode']),
        ]

    def __str__(self):
        return f"Order {self.order_number} - {self.get_status_display()}"

    def get_default_tax_percentage(self):
        """Get default tax percentage based on payment mode"""
        if self.payment_mode == self.PaymentMode.CARD:
            return Decimal('5.00')
        return Decimal('15.00')  # CASH and ONLINE default to 15%

    def calculate_financials(self):
        """
        Calculate all financial fields:
        - gross_sale from order items
        - discount amount (flat or percentage)
        - tax amount (flat or percentage, with defaults)
        - service charges
        - net_sale
        - cashback
        """
        # Ensure all numeric fields are Decimal
        discount = Decimal(str(self.discount)) if self.discount else Decimal('0')
        tax = Decimal(str(self.tax)) if self.tax else None
        service_charges = Decimal(str(self.service_charges)) if self.service_charges else Decimal('5')
        paid = Decimal(str(self.paid)) if self.paid else Decimal('0')

        # Calculate gross sale from items
        self.gross_sale = sum(item.total_price for item in self.items.all())

        # Calculate discount amount
        if self.discount_type == self.DiscountType.PERCENTAGE:
            discount_amount = self.gross_sale * (discount / Decimal('100'))
        else:
            discount_amount = discount

        # Calculate tax amount
        taxable_amount = self.gross_sale - discount_amount
        if tax is None:
            # Use default tax based on payment mode
            tax_percentage = self.get_default_tax_percentage()
            tax_amount = taxable_amount * (tax_percentage / Decimal('100'))
        elif self.tax_type == self.DiscountType.PERCENTAGE:
            tax_amount = taxable_amount * (tax / Decimal('100'))
        else:
            tax_amount = tax

        # Calculate service charges (always percentage)
        service_amount = self.gross_sale * (service_charges / Decimal('100'))

        # Calculate net sale
        self.net_sale = self.gross_sale - discount_amount + tax_amount + service_amount

        # Calculate cashback
        if paid > self.net_sale:
            self.cashback = paid - self.net_sale
        else:
            self.cashback = Decimal('0')

        # Auto-set status based on payment
        if paid > 0 and self.status not in [self.Status.CANCELLED]:
            self.status = self.Status.SETTLED

    def save(self, *args, **kwargs):
        """Generate order number and calculate business date on creation"""
        if not self.order_number:
            # Generate unique order number: ORD-YYYYMMDD-XXXXX
            today = timezone.now().strftime('%Y%m%d')
            random_suffix = str(uuid.uuid4().hex[:5]).upper()
            self.order_number = f"ORD-{today}-{random_suffix}"

        if not self.business_date:
            self.business_date = get_business_date(timezone.now())

        super().save(*args, **kwargs)

    def calculate_total(self):
        """Calculate financials and save - backward compatible method"""
        self.calculate_financials()
        self.save(update_fields=[
            'gross_sale', 'net_sale', 'cashback', 'status', 'updated_at'
        ])
        return self.net_sale


class OrderItem(models.Model):
    """
    Individual items within an order.
    """
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items'
    )
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.PROTECT,
        related_name='order_items'
    )
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Price at time of order'
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='quantity × unit_price'
    )
    notes = models.TextField(
        blank=True,
        help_text='Special instructions for this item'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'order_items'
        verbose_name = 'Order Item'
        verbose_name_plural = 'Order Items'
        ordering = ['created_at']

    def __str__(self):
        return f"{self.quantity}x {self.menu_item.name} in Order {self.order.order_number}"

    def save(self, *args, **kwargs):
        """Calculate total price on save"""
        if not self.unit_price:
            self.unit_price = self.menu_item.price

        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)

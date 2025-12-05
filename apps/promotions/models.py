from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from decimal import Decimal

from apps.menu.models import MenuItem


class Deal(models.Model):
    """
    Bundle/Combo product combining multiple menu items at a fixed price.
    Admin creates deals by selecting menu items and setting a bundle price.
    """
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    image_url = models.URLField(blank=True, null=True)
    deal_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Final price customer pays for this deal'
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'deals'
        verbose_name = 'Deal'
        verbose_name_plural = 'Deals'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} - ${self.deal_price}"

    @property
    def total_real_price(self):
        """
        Calculate the sum of all menu item prices × quantities.
        This shows the true total value before the deal discount.
        """
        total = Decimal('0.00')
        for item in self.items.select_related('menu_item'):
            total += item.menu_item.price * item.quantity
        return total

    @property
    def savings(self):
        """Calculate how much customer saves with this deal."""
        return self.total_real_price - self.deal_price


class DealItem(models.Model):
    """
    Individual menu items included in a deal with their quantities.
    """
    deal = models.ForeignKey(
        Deal,
        on_delete=models.CASCADE,
        related_name='items'
    )
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.PROTECT,
        related_name='deal_items'
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text='Number of this item included in the deal'
    )

    class Meta:
        db_table = 'deal_items'
        verbose_name = 'Deal Item'
        verbose_name_plural = 'Deal Items'
        unique_together = [['deal', 'menu_item']]

    def __str__(self):
        return f"{self.quantity}x {self.menu_item.name} in {self.deal.name}"

    @property
    def subtotal(self):
        """Calculate subtotal for this item (price × quantity)."""
        return self.menu_item.price * self.quantity


class Offer(models.Model):
    """
    Discount offer that can be applied to a menu item or a deal.
    Supports percentage off and Buy 1 Get 1 Free (BOGO) offer types.

    CONSTRAINT: Only one active offer allowed per target (menu_item or deal).
    """

    class TargetType(models.TextChoices):
        MENU_ITEM = 'menu_item', 'Menu Item'
        DEAL = 'deal', 'Deal'

    class OfferType(models.TextChoices):
        PERCENTAGE_OFF = 'percentage_off', 'Percentage Off'
        BOGO = 'bogo', 'Buy 1 Get 1 Free'

    target_type = models.CharField(
        max_length=20,
        choices=TargetType.choices,
        help_text='Whether this offer applies to a menu item or a deal'
    )
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='offers',
        help_text='Menu item this offer applies to (if target_type is menu_item)'
    )
    deal = models.ForeignKey(
        Deal,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='offers',
        help_text='Deal this offer applies to (if target_type is deal)'
    )
    offer_type = models.CharField(
        max_length=20,
        choices=OfferType.choices,
        help_text='Type of discount: percentage off or BOGO'
    )
    discount_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(Decimal('100.00'))],
        help_text='Discount percentage (1-100). Only for percentage_off offers.'
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'offers'
        verbose_name = 'Offer'
        verbose_name_plural = 'Offers'
        ordering = ['-created_at']

    def __str__(self):
        target = self.menu_item.name if self.menu_item else self.deal.name
        if self.offer_type == self.OfferType.BOGO:
            return f"BOGO on {target}"
        return f"{self.discount_percentage}% off {target}"

    def clean(self):
        """
        Validate offer data:
        1. Ensure target matches target_type
        2. Ensure discount_percentage is set for percentage_off offers
        3. Ensure only one active offer per target
        """
        # Validate target matches target_type
        if self.target_type == self.TargetType.MENU_ITEM:
            if not self.menu_item:
                raise ValidationError({'menu_item': 'Menu item is required when target_type is menu_item'})
            if self.deal:
                raise ValidationError({'deal': 'Deal should be empty when target_type is menu_item'})
        elif self.target_type == self.TargetType.DEAL:
            if not self.deal:
                raise ValidationError({'deal': 'Deal is required when target_type is deal'})
            if self.menu_item:
                raise ValidationError({'menu_item': 'Menu item should be empty when target_type is deal'})

        # Validate discount_percentage for percentage_off offers
        if self.offer_type == self.OfferType.PERCENTAGE_OFF:
            if not self.discount_percentage:
                raise ValidationError({
                    'discount_percentage': 'Discount percentage is required for percentage_off offers'
                })
        elif self.offer_type == self.OfferType.BOGO:
            # Clear discount_percentage for BOGO offers
            self.discount_percentage = None

        # Enforce: only one active offer per target
        if self.is_active:
            existing_active = Offer.objects.filter(is_active=True)
            if self.pk:
                existing_active = existing_active.exclude(pk=self.pk)

            if self.target_type == self.TargetType.MENU_ITEM and self.menu_item:
                if existing_active.filter(menu_item=self.menu_item).exists():
                    raise ValidationError(
                        f'An active offer already exists for menu item "{self.menu_item.name}". '
                        'Deactivate the existing offer first.'
                    )
            elif self.target_type == self.TargetType.DEAL and self.deal:
                if existing_active.filter(deal=self.deal).exists():
                    raise ValidationError(
                        f'An active offer already exists for deal "{self.deal.name}". '
                        'Deactivate the existing offer first.'
                    )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def target_name(self):
        """Get the name of the target (menu item or deal)."""
        if self.menu_item:
            return self.menu_item.name
        elif self.deal:
            return self.deal.name
        return None

    @property
    def base_price(self):
        """Get the base price of the target."""
        if self.menu_item:
            return self.menu_item.price
        elif self.deal:
            return self.deal.deal_price
        return Decimal('0.00')

    def calculate_price(self, quantity=1):
        """
        Calculate the effective price after applying the offer.

        For percentage_off: base_price * (1 - discount_percentage / 100)
        For BOGO: paid_qty = ceil(qty / 2), cost = paid_qty * base_price
        """
        import math

        base = self.base_price

        if self.offer_type == self.OfferType.PERCENTAGE_OFF:
            discount_multiplier = 1 - (self.discount_percentage / 100)
            return base * discount_multiplier * quantity
        elif self.offer_type == self.OfferType.BOGO:
            paid_qty = math.ceil(quantity / 2)
            return base * paid_qty

        return base * quantity

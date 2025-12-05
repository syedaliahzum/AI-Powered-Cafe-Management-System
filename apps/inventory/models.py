from django.db import models
from django.conf import settings
from apps.menu.models import MenuItem


class Ingredient(models.Model):
    """
    Raw ingredients used in recipes.
    Tracks current stock levels and minimum thresholds.
    """

    class Unit(models.TextChoices):
        GRAM = 'GRAM', 'Gram'
        LITER = 'LITER', 'Liter'
        PIECE = 'PIECE', 'Piece'

    name = models.CharField(max_length=200, unique=True)
    current_stock = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Current stock in specified unit'
    )
    minimum_stock = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=1000,
        help_text='Minimum stock level before alert'
    )
    unit = models.CharField(
        max_length=10,
        choices=Unit.choices,
        default=Unit.GRAM
    )
    cost_per_unit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text='Cost per unit for inventory valuation'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ingredients'
        verbose_name = 'Ingredient'
        verbose_name_plural = 'Ingredients'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.current_stock} {self.get_unit_display()})"

    @property
    def is_low_stock(self):
        """Check if current stock is below minimum threshold"""
        return self.current_stock < self.minimum_stock

    @property
    def stock_value(self):
        """Calculate total value of current stock"""
        return self.current_stock * self.cost_per_unit


class Recipe(models.Model):
    """
    Links menu items to ingredients with required quantities.
    Defines how much of each ingredient is needed per menu item.
    """
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.CASCADE,
        related_name='recipes'
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name='recipes'
    )
    quantity_needed = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Amount of ingredient needed per single menu item'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'recipes'
        verbose_name = 'Recipe'
        verbose_name_plural = 'Recipes'
        unique_together = [['menu_item', 'ingredient']]
        ordering = ['menu_item__name', 'ingredient__name']

    def __str__(self):
        return f"{self.menu_item.name} -> {self.quantity_needed} {self.ingredient.unit} of {self.ingredient.name}"


class StockMovement(models.Model):
    """
    Tracks all inventory movements for audit trail.
    Records purchases, sales, and manual adjustments.
    """

    class MovementType(models.TextChoices):
        SALE = 'SALE', 'Sale'
        PURCHASE = 'PURCHASE', 'Purchase'
        ADJUSTMENT = 'ADJUSTMENT', 'Adjustment'

    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name='movements'
    )
    quantity_changed = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text='Positive for additions, negative for deductions'
    )
    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices
    )
    reference_order = models.ForeignKey(
        'orders.Order',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_movements',
        help_text='Order that caused this movement (for SALE type)'
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='stock_movements'
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'stock_movements'
        verbose_name = 'Stock Movement'
        verbose_name_plural = 'Stock Movements'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['ingredient', '-created_at']),
            models.Index(fields=['movement_type', '-created_at']),
        ]

    def __str__(self):
        return f"{self.get_movement_type_display()}: {self.quantity_changed} {self.ingredient.unit} of {self.ingredient.name}"

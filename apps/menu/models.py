from django.db import models
import random
import string


class Category(models.Model):
    """
    Food/drink categories for organizing menu items.
    """
    name = models.CharField(max_length=100, unique=True)
    display_order = models.PositiveIntegerField(
        default=0,
        help_text='Order in which category appears in menu'
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'categories'
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    """
    Individual menu items that can be ordered.
    """
    sku = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        null=True,
        blank=True,
        help_text='Auto-generated SKU code'
    )
    name = models.CharField(max_length=200, unique=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='menu_items'
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Price in local currency'
    )
    is_available = models.BooleanField(
        default=True,
        help_text='Whether item is currently available for ordering'
    )
    image_url = models.URLField(blank=True, null=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'menu_items'
        verbose_name = 'Menu Item'
        verbose_name_plural = 'Menu Items'
        ordering = ['category__display_order', 'name']

    def __str__(self):
        return f"{self.sku} - {self.name} - ${self.price}"

    @staticmethod
    def generate_sku():
        """
        Generate unique SKU in format A###### (e.g., A725592)
        """
        while True:
            # Generate 6 random digits
            digits = ''.join(random.choices(string.digits, k=6))
            sku = f'A{digits}'

            # Ensure uniqueness
            if not MenuItem.objects.filter(sku=sku).exists():
                return sku

    def save(self, *args, **kwargs):
        """
        Auto-generate SKU before first save
        """
        if not self.sku:
            self.sku = self.generate_sku()
        super().save(*args, **kwargs)

    def check_ingredient_availability(self, quantity=1):
        """
        Check if all required ingredients are available for this menu item.
        Returns (is_available, missing_ingredients)
        """
        from apps.inventory.models import Recipe

        recipes = Recipe.objects.filter(menu_item=self).select_related('ingredient')
        missing_ingredients = []

        for recipe in recipes:
            required_quantity = recipe.quantity_needed * quantity
            if recipe.ingredient.current_stock < required_quantity:
                missing_ingredients.append({
                    'ingredient': recipe.ingredient.name,
                    'required': required_quantity,
                    'available': recipe.ingredient.current_stock,
                })

        return len(missing_ingredients) == 0, missing_ingredients

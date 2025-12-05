from django.contrib import admin
from .models import Ingredient, Recipe, StockMovement


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ['name', 'current_stock', 'minimum_stock', 'unit', 'is_low_stock', 'stock_value']
    list_filter = ['unit']
    search_fields = ['name']
    ordering = ['name']

    def is_low_stock(self, obj):
        return obj.is_low_stock
    is_low_stock.boolean = True
    is_low_stock.short_description = 'Low Stock'


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ['menu_item', 'ingredient', 'quantity_needed', 'created_at']
    list_filter = ['menu_item__category']
    search_fields = ['menu_item__name', 'ingredient__name']
    ordering = ['menu_item__name', 'ingredient__name']


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ['ingredient', 'quantity_changed', 'movement_type', 'performed_by', 'created_at']
    list_filter = ['movement_type', 'created_at']
    search_fields = ['ingredient__name', 'notes']
    readonly_fields = ['created_at']
    ordering = ['-created_at']

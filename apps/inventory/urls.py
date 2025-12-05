from django.urls import path
from .views import (
    IngredientListCreateView,
    IngredientDetailView,
    LowStockAlertsView,
    StockPurchaseView,
    StockAdjustmentView,
    StockMovementListView,
    RecipeListCreateView,
    RecipeDetailView,
)

urlpatterns = [
    # Stock Operations (specific paths first)
    path('inventory/alerts/', LowStockAlertsView.as_view(), name='low_stock_alerts'),
    path('inventory/purchase/', StockPurchaseView.as_view(), name='stock_purchase'),
    path('inventory/adjustment/', StockAdjustmentView.as_view(), name='stock_adjustment'),
    path('inventory/movements/', StockMovementListView.as_view(), name='stock_movements'),

    # Recipes - Full CRUD
    path('inventory/recipes/', RecipeListCreateView.as_view(), name='recipe_list'),
    path('inventory/recipes/<int:pk>/', RecipeDetailView.as_view(), name='recipe_detail'),

    # Ingredients - Full CRUD (generic paths last)
    path('inventory/', IngredientListCreateView.as_view(), name='inventory_list'),
    path('inventory/<int:pk>/', IngredientDetailView.as_view(), name='inventory_detail'),
]

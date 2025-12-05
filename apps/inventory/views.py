from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum, Q, F
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import Ingredient, StockMovement, Recipe
from .serializers import (
    IngredientSerializer,
    IngredientCreateUpdateSerializer,
    StockMovementSerializer,
    StockPurchaseSerializer,
    StockAdjustmentSerializer,
    RecipeSerializer,
    RecipeCreateUpdateSerializer
)
from apps.authentication.permissions import IsAdminUser, IsAdminOrManager, IsAdminOrReadOnly
from apps.authentication.utils import success_response


@extend_schema_view(
    list=extend_schema(tags=['Inventory']),
    create=extend_schema(tags=['Inventory'])
)
class IngredientListCreateView(generics.ListCreateAPIView):
    """
    List all ingredients or create a new ingredient.

    GET: All authenticated users can list ingredients.
    POST: Only admin can create ingredients.

    Query parameters:
        - search: Search by ingredient name (case-insensitive)
        - page: Page number for pagination
        - page_size: Number of items per page (max 100)
    """
    permission_classes = [IsAdminOrReadOnly]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return IngredientCreateUpdateSerializer
        return IngredientSerializer

    def get_queryset(self):
        queryset = Ingredient.objects.all()

        # Search by ingredient name
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(name__icontains=search)

        return queryset.order_by('name')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ingredient = serializer.save()
        return success_response(
            data=IngredientSerializer(ingredient).data,
            message='Ingredient created successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema_view(
    retrieve=extend_schema(tags=['Inventory']),
    update=extend_schema(tags=['Inventory']),
    partial_update=extend_schema(tags=['Inventory']),
    destroy=extend_schema(tags=['Inventory'])
)
class IngredientDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete an ingredient.

    GET: All authenticated users.
    PUT/PATCH/DELETE: Only admin.
    """
    permission_classes = [IsAdminOrReadOnly]
    queryset = Ingredient.objects.all()

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return IngredientCreateUpdateSerializer
        return IngredientSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return success_response(data=serializer.data)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return success_response(
            data=IngredientSerializer(instance).data,
            message='Ingredient updated successfully'
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Check if ingredient is used in recipes
        if instance.recipes.exists():
            return success_response(
                data={},
                message='Cannot delete ingredient used in recipes. Remove recipe associations first.',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # Check if ingredient has stock movements
        if instance.movements.exists():
            return success_response(
                data={},
                message='Cannot delete ingredient with stock history. Consider setting stock to 0 instead.',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        self.perform_destroy(instance)
        return success_response(
            data={},
            message='Ingredient deleted successfully'
        )


@extend_schema(tags=['Inventory'])
class LowStockAlertsView(APIView):
    """
    Get list of ingredients below minimum stock level.
    """
    permission_classes = [IsAdminOrManager]

    def get(self, request):
        low_stock_items = Ingredient.objects.filter(
            current_stock__lt=F('minimum_stock')
        ).order_by('current_stock')

        serializer = IngredientSerializer(low_stock_items, many=True)
        return success_response(
            data=serializer.data,
            message=f'{low_stock_items.count()} items below minimum stock'
        )


@extend_schema(tags=['Inventory'])
class StockPurchaseView(APIView):
    """
    Record stock purchases.
    Increases ingredient stock and creates movement record.
    """
    permission_classes = [IsAdminOrManager]

    def post(self, request):
        serializer = StockPurchaseSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        movement = serializer.save()

        return success_response(
            data=StockMovementSerializer(movement).data,
            message='Stock purchase recorded successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema(tags=['Inventory'])
class StockAdjustmentView(APIView):
    """
    Manual stock adjustment (admin only).
    Used for corrections, waste, spillage, etc.
    """
    permission_classes = [IsAdminUser]

    def post(self, request):
        serializer = StockAdjustmentSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        movement = serializer.save()

        return success_response(
            data=StockMovementSerializer(movement).data,
            message='Stock adjusted successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema(tags=['Inventory'])
class StockMovementListView(generics.ListAPIView):
    """
    List stock movement history.

    Query parameters:
        - ingredient: Filter by ingredient ID
        - type: Filter by movement type (PURCHASE, SALE, ADJUSTMENT)
        - start_date: Filter by start date (YYYY-MM-DD)
        - end_date: Filter by end date (YYYY-MM-DD)
        - page: Page number for pagination
        - page_size: Number of items per page (max 100)
    """
    permission_classes = [IsAdminOrManager]
    serializer_class = StockMovementSerializer

    def get_queryset(self):
        queryset = StockMovement.objects.select_related(
            'ingredient', 'performed_by'
        ).all()

        # Filter by ingredient
        ingredient_id = self.request.query_params.get('ingredient')
        if ingredient_id:
            queryset = queryset.filter(ingredient_id=ingredient_id)

        # Filter by movement type
        movement_type = self.request.query_params.get('type')
        if movement_type:
            queryset = queryset.filter(movement_type=movement_type)

        # Filter by date range
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date:
            queryset = queryset.filter(created_at__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__date__lte=end_date)

        return queryset.order_by('-created_at')


@extend_schema_view(
    list=extend_schema(tags=['Recipes']),
    create=extend_schema(tags=['Recipes'])
)
class RecipeListCreateView(generics.ListCreateAPIView):
    """
    List all recipes or create a new recipe (admin only).
    Shows ingredient requirements for each menu item.

    Query parameters:
        - menu_item: Filter by menu item ID
        - ingredient: Filter by ingredient ID
        - page: Page number for pagination
        - page_size: Number of items per page (max 100)
    """
    permission_classes = [IsAdminUser]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return RecipeCreateUpdateSerializer
        return RecipeSerializer

    def get_queryset(self):
        queryset = Recipe.objects.select_related('menu_item', 'ingredient').all()

        # Filter by menu item
        menu_item_id = self.request.query_params.get('menu_item')
        if menu_item_id:
            queryset = queryset.filter(menu_item_id=menu_item_id)

        # Filter by ingredient
        ingredient_id = self.request.query_params.get('ingredient')
        if ingredient_id:
            queryset = queryset.filter(ingredient_id=ingredient_id)

        return queryset.order_by('menu_item__name', 'ingredient__name')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recipe = serializer.save()
        return success_response(
            data=RecipeSerializer(recipe).data,
            message='Recipe created successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema_view(
    retrieve=extend_schema(tags=['Recipes']),
    update=extend_schema(tags=['Recipes']),
    partial_update=extend_schema(tags=['Recipes']),
    destroy=extend_schema(tags=['Recipes'])
)
class RecipeDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a recipe (admin only).
    """
    permission_classes = [IsAdminUser]
    queryset = Recipe.objects.select_related('menu_item', 'ingredient').all()

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return RecipeCreateUpdateSerializer
        return RecipeSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return success_response(data=serializer.data)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return success_response(
            data=RecipeSerializer(instance).data,
            message='Recipe updated successfully'
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return success_response(
            data={},
            message='Recipe deleted successfully'
        )

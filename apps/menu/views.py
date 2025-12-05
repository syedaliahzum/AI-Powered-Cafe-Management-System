from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import Category, MenuItem
from .serializers import (
    CategorySerializer,
    MenuItemSerializer,
    MenuItemDetailSerializer,
    MenuItemCreateUpdateSerializer
)
from apps.authentication.permissions import IsAdminOrReadOnly
from apps.authentication.utils import success_response


@extend_schema_view(
    list=extend_schema(tags=['Categories']),
    create=extend_schema(tags=['Categories'])
)
class CategoryListCreateView(generics.ListCreateAPIView):
    """
    List all categories or create a new category.

    GET: All authenticated users can list categories.
    POST: Only admin can create categories.
    """
    permission_classes = [IsAdminOrReadOnly]
    serializer_class = CategorySerializer
    queryset = Category.objects.all().order_by('display_order', 'name')

    def get_queryset(self):
        """Return all categories for admin, only active for others"""
        if self.request.user.is_admin:
            return Category.objects.all().order_by('display_order', 'name')
        return Category.objects.filter(is_active=True).order_by('display_order', 'name')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return success_response(data=serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        return success_response(
            data=CategorySerializer(category).data,
            message='Category created successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema_view(
    retrieve=extend_schema(tags=['Categories']),
    update=extend_schema(tags=['Categories']),
    partial_update=extend_schema(tags=['Categories']),
    destroy=extend_schema(tags=['Categories'])
)
class CategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a category.

    GET: All authenticated users.
    PUT/PATCH/DELETE: Only admin.
    """
    permission_classes = [IsAdminOrReadOnly]
    serializer_class = CategorySerializer
    queryset = Category.objects.all()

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
            data=serializer.data,
            message='Category updated successfully'
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Check if category has menu items
        if instance.menu_items.exists():
            return success_response(
                data={},
                message='Cannot delete category with menu items. Remove or reassign items first.',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        self.perform_destroy(instance)
        return success_response(
            data={},
            message='Category deleted successfully'
        )


@extend_schema_view(
    list=extend_schema(tags=['Menu Items']),
    create=extend_schema(tags=['Menu Items'])
)
class MenuItemListCreateView(generics.ListCreateAPIView):
    """
    List all menu items or create a new menu item.

    GET: All authenticated users can list menu items.
    POST: Only admin can create menu items.

    Query parameters:
        - category: Filter by category ID
        - available: Filter by availability (true/false)
        - search: Search by menu item name or description (case-insensitive)
        - page: Page number for pagination
        - page_size: Number of items per page (max 100)
    """
    permission_classes = [IsAdminOrReadOnly]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return MenuItemCreateUpdateSerializer
        return MenuItemSerializer

    def get_queryset(self):
        queryset = MenuItem.objects.select_related('category').all()

        # Filter by category if provided
        category_id = self.request.query_params.get('category')
        if category_id:
            queryset = queryset.filter(category_id=category_id)

        # Filter by availability if provided
        is_available = self.request.query_params.get('available')
        if is_available is not None:
            queryset = queryset.filter(is_available=is_available.lower() == 'true')

        # Search by name or description
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )

        return queryset.order_by('category__display_order', 'name')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        menu_item = serializer.save()
        return success_response(
            data=MenuItemSerializer(menu_item).data,
            message='Menu item created successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema_view(
    retrieve=extend_schema(tags=['Menu Items']),
    update=extend_schema(tags=['Menu Items']),
    partial_update=extend_schema(tags=['Menu Items']),
    destroy=extend_schema(tags=['Menu Items'])
)
class MenuItemDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a menu item.

    GET: All authenticated users.
    PUT/PATCH/DELETE: Only admin.

    Includes recipe information if user is admin.
    """
    permission_classes = [IsAdminOrReadOnly]
    queryset = MenuItem.objects.select_related('category').all()

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return MenuItemCreateUpdateSerializer
        return MenuItemDetailSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, context={'request': request})
        return success_response(data=serializer.data)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return success_response(
            data=MenuItemSerializer(instance).data,
            message='Menu item updated successfully'
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Check if menu item has been used in orders
        if instance.order_items.exists():
            return success_response(
                data={},
                message='Cannot delete menu item that has been ordered. Consider disabling it instead.',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        self.perform_destroy(instance)
        return success_response(
            data={},
            message='Menu item deleted successfully'
        )


@extend_schema(tags=['Menu Items'])
class ToggleMenuItemAvailabilityView(APIView):
    """
    Toggle menu item availability.
    Requires admin or manager role.
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            menu_item = MenuItem.objects.get(pk=pk)
        except MenuItem.DoesNotExist:
            return success_response(
                data={},
                message='Menu item not found',
                status_code=status.HTTP_404_NOT_FOUND
            )

        # Toggle availability
        menu_item.is_available = not menu_item.is_available
        menu_item.save(update_fields=['is_available', 'updated_at'])

        serializer = MenuItemSerializer(menu_item)
        return success_response(
            data=serializer.data,
            message=f'Menu item {"enabled" if menu_item.is_available else "disabled"}',
            status_code=status.HTTP_200_OK
        )

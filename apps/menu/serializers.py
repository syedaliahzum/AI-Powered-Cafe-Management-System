from rest_framework import serializers
from .models import Category, MenuItem
from apps.inventory.models import Recipe


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for Category model"""

    class Meta:
        model = Category
        fields = ['id', 'name', 'display_order', 'is_active', 'created_at']
        read_only_fields = ['created_at']


class MenuItemSerializer(serializers.ModelSerializer):
    """Serializer for MenuItem model with category details"""
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = MenuItem
        fields = [
            'id', 'sku', 'name', 'category', 'category_name', 'price',
            'is_available', 'image_url', 'description', 'created_at'
        ]
        read_only_fields = ['sku', 'created_at']


class RecipeDetailSerializer(serializers.Serializer):
    """Serializer for displaying recipe information (admin only)"""
    ingredient_name = serializers.CharField()
    quantity_needed = serializers.DecimalField(max_digits=10, decimal_places=2)
    unit = serializers.CharField()


class MenuItemDetailSerializer(serializers.ModelSerializer):
    """Detailed menu item serializer with recipe information"""
    category_name = serializers.CharField(source='category.name', read_only=True)
    recipes = serializers.SerializerMethodField()

    class Meta:
        model = MenuItem
        fields = [
            'id', 'sku', 'name', 'category', 'category_name', 'price',
            'is_available', 'image_url', 'description', 'recipes', 'created_at'
        ]
        read_only_fields = ['sku', 'created_at']

    def get_recipes(self, obj):
        """Get recipe details if user is admin"""
        request = self.context.get('request')
        if request and hasattr(request.user, 'is_admin') and request.user.is_admin:
            recipes = Recipe.objects.filter(menu_item=obj).select_related('ingredient')
            return [
                {
                    'ingredient_name': r.ingredient.name,
                    'quantity_needed': str(r.quantity_needed),
                    'unit': r.ingredient.get_unit_display()
                }
                for r in recipes
            ]
        return None


class MenuItemCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating menu items (admin only)"""

    class Meta:
        model = MenuItem
        fields = [
            'id', 'sku', 'name', 'category', 'price',
            'is_available', 'image_url', 'description'
        ]
        read_only_fields = ['id', 'sku']

    def validate_price(self, value):
        """Ensure price is positive"""
        if value <= 0:
            raise serializers.ValidationError('Price must be greater than zero')
        return value

    def validate_category(self, value):
        """Ensure category is active"""
        if not value.is_active:
            raise serializers.ValidationError('Cannot assign to inactive category')
        return value

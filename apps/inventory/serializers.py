from rest_framework import serializers
from .models import Ingredient, Recipe, StockMovement


class IngredientSerializer(serializers.ModelSerializer):
    """Serializer for Ingredient model"""
    is_low_stock = serializers.BooleanField(read_only=True)
    stock_value = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    unit_display = serializers.CharField(source='get_unit_display', read_only=True)

    class Meta:
        model = Ingredient
        fields = [
            'id', 'name', 'current_stock', 'minimum_stock', 'unit', 'unit_display',
            'cost_per_unit', 'is_low_stock', 'stock_value', 'created_at'
        ]
        read_only_fields = ['created_at']


class IngredientCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating ingredients (admin only)"""

    class Meta:
        model = Ingredient
        fields = [
            'id', 'name', 'current_stock', 'minimum_stock', 'unit', 'cost_per_unit'
        ]
        read_only_fields = ['id']

    def validate_current_stock(self, value):
        """Ensure stock is not negative"""
        if value < 0:
            raise serializers.ValidationError('Stock cannot be negative')
        return value

    def validate_minimum_stock(self, value):
        """Ensure minimum stock is not negative"""
        if value < 0:
            raise serializers.ValidationError('Minimum stock cannot be negative')
        return value

    def validate_cost_per_unit(self, value):
        """Ensure cost is not negative"""
        if value < 0:
            raise serializers.ValidationError('Cost per unit cannot be negative')
        return value


class RecipeSerializer(serializers.ModelSerializer):
    """Serializer for Recipe model"""
    menu_item_name = serializers.CharField(source='menu_item.name', read_only=True)
    ingredient_name = serializers.CharField(source='ingredient.name', read_only=True)
    ingredient_unit = serializers.CharField(source='ingredient.get_unit_display', read_only=True)

    class Meta:
        model = Recipe
        fields = [
            'id', 'menu_item', 'menu_item_name', 'ingredient',
            'ingredient_name', 'ingredient_unit', 'quantity_needed', 'created_at'
        ]
        read_only_fields = ['created_at']


class RecipeCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating recipes (admin only)"""

    class Meta:
        model = Recipe
        fields = ['id', 'menu_item', 'ingredient', 'quantity_needed']
        read_only_fields = ['id']

    def validate_quantity_needed(self, value):
        """Ensure quantity is positive"""
        if value <= 0:
            raise serializers.ValidationError('Quantity needed must be greater than zero')
        return value

    def validate(self, attrs):
        """Check for duplicate recipe (same menu_item + ingredient)"""
        menu_item = attrs.get('menu_item')
        ingredient = attrs.get('ingredient')

        # Skip validation during update if these fields aren't changing
        if self.instance:
            menu_item = menu_item or self.instance.menu_item
            ingredient = ingredient or self.instance.ingredient

            # Check if another recipe exists with same combination
            existing = Recipe.objects.filter(
                menu_item=menu_item,
                ingredient=ingredient
            ).exclude(pk=self.instance.pk)
        else:
            existing = Recipe.objects.filter(
                menu_item=menu_item,
                ingredient=ingredient
            )

        if existing.exists():
            raise serializers.ValidationError(
                'A recipe with this menu item and ingredient already exists'
            )

        return attrs


class StockMovementSerializer(serializers.ModelSerializer):
    """Serializer for StockMovement model"""
    ingredient_name = serializers.CharField(source='ingredient.name', read_only=True)
    performed_by_username = serializers.CharField(source='performed_by.username', read_only=True)
    movement_type_display = serializers.CharField(source='get_movement_type_display', read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            'id', 'ingredient', 'ingredient_name', 'quantity_changed',
            'movement_type', 'movement_type_display', 'reference_order',
            'performed_by', 'performed_by_username', 'notes', 'created_at'
        ]
        read_only_fields = ['created_at']


class StockPurchaseSerializer(serializers.Serializer):
    """Serializer for recording stock purchases"""
    ingredient = serializers.PrimaryKeyRelatedField(queryset=Ingredient.objects.all())
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0.01)
    notes = serializers.CharField(required=False, allow_blank=True)

    def create(self, validated_data):
        """Create stock movement and update ingredient stock"""
        ingredient = validated_data['ingredient']
        quantity = validated_data['quantity']
        notes = validated_data.get('notes', '')
        user = self.context['request'].user

        # Update ingredient stock
        ingredient.current_stock += quantity
        ingredient.save(update_fields=['current_stock', 'updated_at'])

        # Create movement record
        movement = StockMovement.objects.create(
            ingredient=ingredient,
            quantity_changed=quantity,
            movement_type=StockMovement.MovementType.PURCHASE,
            performed_by=user,
            notes=notes
        )

        return movement


class StockAdjustmentSerializer(serializers.Serializer):
    """Serializer for manual stock adjustments (admin only)"""
    ingredient = serializers.PrimaryKeyRelatedField(queryset=Ingredient.objects.all())
    new_stock_level = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    reason = serializers.CharField(required=True)

    def create(self, validated_data):
        """Adjust stock level and create movement record"""
        ingredient = validated_data['ingredient']
        new_stock = validated_data['new_stock_level']
        reason = validated_data['reason']
        user = self.context['request'].user

        # Calculate difference
        difference = new_stock - ingredient.current_stock

        # Update ingredient stock
        ingredient.current_stock = new_stock
        ingredient.save(update_fields=['current_stock', 'updated_at'])

        # Create movement record
        movement = StockMovement.objects.create(
            ingredient=ingredient,
            quantity_changed=difference,
            movement_type=StockMovement.MovementType.ADJUSTMENT,
            performed_by=user,
            notes=f'Manual adjustment: {reason}'
        )

        return movement

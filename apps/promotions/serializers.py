from rest_framework import serializers
from decimal import Decimal
import math

from .models import Deal, DealItem, Offer
from apps.menu.models import MenuItem


class DealItemSerializer(serializers.ModelSerializer):
    """Serializer for items within a deal."""
    menu_item_name = serializers.CharField(source='menu_item.name', read_only=True)
    menu_item_price = serializers.DecimalField(
        source='menu_item.price',
        max_digits=10,
        decimal_places=2,
        read_only=True
    )
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = DealItem
        fields = ['id', 'menu_item', 'menu_item_name', 'menu_item_price', 'quantity', 'subtotal']


class DealItemCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating deal items."""

    class Meta:
        model = DealItem
        fields = ['menu_item', 'quantity']

    def validate_menu_item(self, value):
        if not value.is_available:
            raise serializers.ValidationError('Cannot add unavailable menu item to deal')
        return value

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError('Quantity must be at least 1')
        return value


class DealSerializer(serializers.ModelSerializer):
    """Serializer for reading deals."""
    items = DealItemSerializer(many=True, read_only=True)
    total_real_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    savings = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    active_offer = serializers.SerializerMethodField()

    class Meta:
        model = Deal
        fields = [
            'id', 'name', 'description', 'image_url', 'deal_price',
            'total_real_price', 'savings', 'is_active', 'items',
            'active_offer', 'created_at', 'updated_at'
        ]

    def get_active_offer(self, obj):
        """Get the active offer for this deal if any."""
        offer = obj.offers.filter(is_active=True).first()
        if offer:
            return {
                'id': offer.id,
                'offer_type': offer.offer_type,
                'discount_percentage': offer.discount_percentage
            }
        return None


class DealCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating deals."""
    items = DealItemCreateSerializer(many=True)

    class Meta:
        model = Deal
        fields = ['id', 'name', 'description', 'image_url', 'deal_price', 'is_active', 'items']

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError('Deal must have at least one item')
        return value

    def validate_deal_price(self, value):
        if value <= 0:
            raise serializers.ValidationError('Deal price must be greater than zero')
        return value

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        deal = Deal.objects.create(**validated_data)

        for item_data in items_data:
            DealItem.objects.create(deal=deal, **item_data)

        return deal

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)

        # Update deal fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update items if provided
        if items_data is not None:
            # Remove existing items
            instance.items.all().delete()
            # Create new items
            for item_data in items_data:
                DealItem.objects.create(deal=instance, **item_data)

        return instance


class OfferSerializer(serializers.ModelSerializer):
    """Serializer for reading offers."""
    target_name = serializers.CharField(read_only=True)
    base_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    discounted_price = serializers.SerializerMethodField()

    class Meta:
        model = Offer
        fields = [
            'id', 'target_type', 'menu_item', 'deal', 'target_name',
            'offer_type', 'discount_percentage', 'base_price',
            'discounted_price', 'is_active', 'created_at', 'updated_at'
        ]

    def get_discounted_price(self, obj):
        """Calculate discounted price for quantity of 1."""
        return obj.calculate_price(quantity=1)


class OfferCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating offers."""

    class Meta:
        model = Offer
        fields = [
            'id', 'target_type', 'menu_item', 'deal',
            'offer_type', 'discount_percentage', 'is_active'
        ]

    def validate(self, attrs):
        target_type = attrs.get('target_type')
        menu_item = attrs.get('menu_item')
        deal = attrs.get('deal')
        offer_type = attrs.get('offer_type')
        discount_percentage = attrs.get('discount_percentage')
        is_active = attrs.get('is_active', True)

        # Validate target matches target_type
        if target_type == Offer.TargetType.MENU_ITEM:
            if not menu_item:
                raise serializers.ValidationError({
                    'menu_item': 'Menu item is required when target_type is menu_item'
                })
            if deal:
                raise serializers.ValidationError({
                    'deal': 'Deal should not be provided when target_type is menu_item'
                })
        elif target_type == Offer.TargetType.DEAL:
            if not deal:
                raise serializers.ValidationError({
                    'deal': 'Deal is required when target_type is deal'
                })
            if menu_item:
                raise serializers.ValidationError({
                    'menu_item': 'Menu item should not be provided when target_type is deal'
                })

        # Validate discount_percentage for percentage_off offers
        if offer_type == Offer.OfferType.PERCENTAGE_OFF:
            if not discount_percentage:
                raise serializers.ValidationError({
                    'discount_percentage': 'Discount percentage is required for percentage_off offers'
                })

        # Check for existing active offer on target
        if is_active:
            existing_query = Offer.objects.filter(is_active=True)
            if self.instance:
                existing_query = existing_query.exclude(pk=self.instance.pk)

            if target_type == Offer.TargetType.MENU_ITEM and menu_item:
                if existing_query.filter(menu_item=menu_item).exists():
                    raise serializers.ValidationError({
                        'menu_item': f'An active offer already exists for "{menu_item.name}". Deactivate it first.'
                    })
            elif target_type == Offer.TargetType.DEAL and deal:
                if existing_query.filter(deal=deal).exists():
                    raise serializers.ValidationError({
                        'deal': f'An active offer already exists for "{deal.name}". Deactivate it first.'
                    })

        return attrs


class OfferCalculationSerializer(serializers.Serializer):
    """Serializer for calculating prices with offers."""
    offer_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)


class OfferPriceResponseSerializer(serializers.Serializer):
    """Response serializer for offer price calculations."""
    base_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    quantity = serializers.IntegerField()
    offer_type = serializers.CharField()
    discount_percentage = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    paid_quantity = serializers.IntegerField()
    free_quantity = serializers.IntegerField()
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    savings = serializers.DecimalField(max_digits=10, decimal_places=2)

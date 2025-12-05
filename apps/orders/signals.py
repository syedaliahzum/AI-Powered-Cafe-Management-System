from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db import transaction
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .models import OrderItem
from apps.inventory.models import StockMovement, Ingredient


@receiver(post_save, sender=OrderItem)
def deduct_inventory(sender, instance, created, **kwargs):
    """
    Automatically deduct inventory when an order item is created.
    Creates stock movement records for audit trail.
    Runs within the same transaction as order creation.
    """
    if not created:
        # Only process new order items, not updates
        return

    # Get all recipes for this menu item
    recipes = instance.menu_item.recipes.select_related('ingredient')

    for recipe in recipes:
        quantity_to_deduct = recipe.quantity_needed * instance.quantity

        # Update ingredient stock
        ingredient = recipe.ingredient
        ingredient.current_stock -= quantity_to_deduct
        ingredient.save(update_fields=['current_stock', 'updated_at'])

        # Create stock movement record for audit trail
        StockMovement.objects.create(
            ingredient=ingredient,
            quantity_changed=-quantity_to_deduct,
            movement_type=StockMovement.MovementType.SALE,
            reference_order=instance.order,
            performed_by=instance.order.created_by,
            notes=f'Order {instance.order.order_number}: {instance.quantity}x {instance.menu_item.name}'
        )

        # Check for low stock and log warning
        if ingredient.is_low_stock:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(
                f'Low stock alert: {ingredient.name} is at {ingredient.current_stock} {ingredient.get_unit_display()}, '
                f'minimum is {ingredient.minimum_stock}'
            )


@receiver(post_save, sender='orders.Order')
def send_order_notification(sender, instance, created, **kwargs):
    """
    Send WebSocket notification when order is created or updated.
    Enables real-time updates across all connected clients.
    """
    from .serializers import OrderSerializer

    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return

        # Serialize the order data
        serializer = OrderSerializer(instance)

        # Determine event type
        event_type = 'order_created' if created else 'order_status_changed'

        # Send to WebSocket group
        async_to_sync(channel_layer.group_send)(
            'orders',
            {
                'type': event_type,
                'order': serializer.data
            }
        )
    except Exception as e:
        # Don't fail the request if WebSocket notification fails
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f'Failed to send WebSocket notification: {str(e)}')

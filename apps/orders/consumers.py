import json
from channels.generic.websocket import AsyncWebsocketConsumer


class OrderConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time order updates.
    Clients connect to receive instant notifications when orders are created or updated.
    """

    async def connect(self):
        """Accept WebSocket connection and add to orders group"""
        self.room_group_name = 'orders'

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

        # Send confirmation message
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'message': 'Connected to order updates'
        }))

    async def disconnect(self, close_code):
        """Remove from orders group on disconnect"""
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        """Handle messages from WebSocket (if needed for future features)"""
        try:
            data = json.loads(text_data)
            # For now, just echo back any received messages
            await self.send(text_data=json.dumps({
                'type': 'message_received',
                'data': data
            }))
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON'
            }))

    async def order_created(self, event):
        """
        Handler for order_created events.
        Sends new order data to WebSocket client.
        """
        await self.send(text_data=json.dumps({
            'type': 'new_order',
            'order': event['order']
        }))

    async def order_status_changed(self, event):
        """
        Handler for order_status_changed events.
        Sends order status update to WebSocket client.
        """
        await self.send(text_data=json.dumps({
            'type': 'status_update',
            'order': event['order']
        }))

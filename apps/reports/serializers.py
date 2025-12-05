from rest_framework import serializers
from .models import DailyReport


class DailyReportSerializer(serializers.ModelSerializer):
    """Serializer for DailyReport model"""

    class Meta:
        model = DailyReport
        fields = [
            'id', 'business_date', 'total_sales', 'total_orders',
            'items_sold', 'inventory_consumed', 'generated_at'
        ]
        read_only_fields = fields


class ConsumptionItemSerializer(serializers.Serializer):
    """Serializer for consumption item in historic report"""
    ingredient = serializers.CharField()
    unit = serializers.CharField()
    quantity_used = serializers.FloatField()


class PaymentModesSerializer(serializers.Serializer):
    """Serializer for payment modes breakdown"""
    cash = serializers.FloatField()
    card = serializers.FloatField()


class HistoricReportItemSerializer(serializers.Serializer):
    """Serializer for a single day's report"""
    date = serializers.DateField()
    total_orders = serializers.IntegerField()
    total_sales = serializers.FloatField()
    payment_modes = PaymentModesSerializer()
    consumption = ConsumptionItemSerializer(many=True)


class HistoricReportSerializer(serializers.Serializer):
    """Serializer for historic report response"""
    count = serializers.IntegerField()
    total_pages = serializers.IntegerField()
    current_page = serializers.IntegerField()
    page_size = serializers.IntegerField()
    from_date = serializers.DateField()
    to_date = serializers.DateField()
    results = HistoricReportItemSerializer(many=True)

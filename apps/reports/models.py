from django.db import models


class DailyReport(models.Model):
    """
    Automated daily business reports.
    Generated at 2:30 AM for previous business day.
    """
    business_date = models.DateField(
        unique=True,
        help_text='Business day this report covers'
    )
    total_sales = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Total revenue for the day'
    )
    total_orders = models.PositiveIntegerField(
        default=0,
        help_text='Number of orders completed'
    )
    items_sold = models.JSONField(
        default=dict,
        help_text='Breakdown of items sold: {item_name: quantity}'
    )
    inventory_consumed = models.JSONField(
        default=dict,
        help_text='Ingredients used: {ingredient_name: quantity}'
    )
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'daily_reports'
        verbose_name = 'Daily Report'
        verbose_name_plural = 'Daily Reports'
        ordering = ['-business_date']
        indexes = [
            models.Index(fields=['-business_date']),
        ]

    def __str__(self):
        return f"Report for {self.business_date}: ${self.total_sales} ({self.total_orders} orders)"

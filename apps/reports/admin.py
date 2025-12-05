from django.contrib import admin
from .models import DailyReport


@admin.register(DailyReport)
class DailyReportAdmin(admin.ModelAdmin):
    list_display = ['business_date', 'total_sales', 'total_orders', 'generated_at']
    search_fields = ['business_date']
    readonly_fields = ['generated_at']
    ordering = ['-business_date']

    def has_add_permission(self, request):
        # Reports are auto-generated, not manually created
        return False

    def has_delete_permission(self, request, obj=None):
        # Only superusers can delete reports
        return request.user.is_superuser

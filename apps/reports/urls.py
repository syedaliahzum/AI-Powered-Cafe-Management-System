from django.urls import path
from .views import (
    DailyReportListView,
    TodayReportView,
    SalesSummaryView,
    ConsumptionReportView,
    HistoricReportView,
)

urlpatterns = [
    path('reports/daily/', DailyReportListView.as_view(), name='daily_reports'),
    path('reports/today/', TodayReportView.as_view(), name='today_report'),
    path('reports/sales-summary/', SalesSummaryView.as_view(), name='sales_summary'),
    path('reports/consumption/', ConsumptionReportView.as_view(), name='consumption_report'),
    path('reports/historic/', HistoricReportView.as_view(), name='historic_report'),
]

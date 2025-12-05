from django.urls import path
from .views import (
    OrderListCreateView,
    OrderDetailView,
    UpdateOrderStatusView,
    CancelOrderView,
    UpdateOrderItemView,
    AddOrderItemsView,
)

urlpatterns = [
    path('orders/', OrderListCreateView.as_view(), name='order_list_create'),
    path('orders/<int:pk>/', OrderDetailView.as_view(), name='order_detail'),
    path('orders/<int:pk>/status/', UpdateOrderStatusView.as_view(), name='update_order_status'),
    path('orders/<int:pk>/cancel/', CancelOrderView.as_view(), name='cancel_order'),
    path('orders/<int:pk>/items/', AddOrderItemsView.as_view(), name='add_order_items'),
    path('order-item/<int:pk>/', UpdateOrderItemView.as_view(), name='update_order_item'),
]

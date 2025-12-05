from django.urls import path
from .views import (
    CategoryListCreateView,
    CategoryDetailView,
    MenuItemListCreateView,
    MenuItemDetailView,
    ToggleMenuItemAvailabilityView,
)

urlpatterns = [
    # Categories - Full CRUD
    path('categories/', CategoryListCreateView.as_view(), name='category_list'),
    path('categories/<int:pk>/', CategoryDetailView.as_view(), name='category_detail'),

    # Menu Items - Full CRUD
    path('menu-items/', MenuItemListCreateView.as_view(), name='menu_item_list'),
    path('menu-items/<int:pk>/', MenuItemDetailView.as_view(), name='menu_item_detail'),
    path('menu-items/<int:pk>/availability/', ToggleMenuItemAvailabilityView.as_view(), name='toggle_availability'),
]

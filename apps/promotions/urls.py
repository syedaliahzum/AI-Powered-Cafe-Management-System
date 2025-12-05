from django.urls import path
from .views import (
    DealListCreateView,
    DealDetailView,
    OfferListCreateView,
    OfferDetailView,
    CalculateOfferPriceView,
)

urlpatterns = [
    # Deals - Full CRUD
    path('deals/', DealListCreateView.as_view(), name='deal_list'),
    path('deals/<int:pk>/', DealDetailView.as_view(), name='deal_detail'),

    # Offers - Full CRUD
    path('offers/', OfferListCreateView.as_view(), name='offer_list'),
    path('offers/<int:pk>/', OfferDetailView.as_view(), name='offer_detail'),
    path('offers/calculate/', CalculateOfferPriceView.as_view(), name='offer_calculate'),
]

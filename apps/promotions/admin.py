from django.contrib import admin
from .models import Deal, DealItem, Offer


class DealItemInline(admin.TabularInline):
    model = DealItem
    extra = 1
    autocomplete_fields = ['menu_item']


@admin.register(Deal)
class DealAdmin(admin.ModelAdmin):
    list_display = ['name', 'deal_price', 'total_real_price', 'savings', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']
    inlines = [DealItemInline]
    readonly_fields = ['total_real_price', 'savings']


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'target_type', 'offer_type', 'discount_percentage', 'is_active', 'created_at']
    list_filter = ['target_type', 'offer_type', 'is_active']
    search_fields = ['menu_item__name', 'deal__name']
    autocomplete_fields = ['menu_item', 'deal']

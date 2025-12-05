from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter
import math
from decimal import Decimal

from apps.authentication.permissions import IsAdminUser, IsAdminOrReadOnly
from apps.authentication.utils import success_response
from .models import Deal, Offer
from .serializers import (
    DealSerializer,
    DealCreateUpdateSerializer,
    OfferSerializer,
    OfferCreateUpdateSerializer,
    OfferCalculationSerializer,
    OfferPriceResponseSerializer,
)


# =============================================================================
# DEALS VIEWS
# =============================================================================

@extend_schema_view(
    get=extend_schema(
        tags=['Deals'],
        summary='List all deals',
        description='Get a list of all deals. Optionally filter by active status.'
    ),
    post=extend_schema(
        tags=['Deals'],
        summary='Create a new deal',
        description='Create a new bundle/combo deal with multiple menu items. Admin only.'
    )
)
class DealListCreateView(generics.ListCreateAPIView):
    """List all deals or create a new deal."""
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = Deal.objects.prefetch_related('items__menu_item', 'offers')
        is_active = self.request.query_params.get('active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        return queryset

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return DealCreateUpdateSerializer
        return DealSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = DealSerializer(queryset, many=True)
        return success_response(data=serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = DealCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deal = serializer.save()
        return success_response(
            data=DealSerializer(deal).data,
            message='Deal created successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema_view(
    get=extend_schema(
        tags=['Deals'],
        summary='Get deal details',
        description='Get details of a specific deal including all items.'
    ),
    put=extend_schema(
        tags=['Deals'],
        summary='Update a deal',
        description='Update an existing deal. Admin only.'
    ),
    patch=extend_schema(
        tags=['Deals'],
        summary='Partially update a deal',
        description='Partially update an existing deal. Admin only.'
    ),
    delete=extend_schema(
        tags=['Deals'],
        summary='Delete a deal',
        description='Delete a deal. Admin only.'
    )
)
class DealDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a deal."""
    permission_classes = [IsAdminOrReadOnly]
    queryset = Deal.objects.prefetch_related('items__menu_item', 'offers')

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return DealCreateUpdateSerializer
        return DealSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = DealSerializer(instance)
        return success_response(data=serializer.data)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = DealCreateUpdateSerializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        deal = serializer.save()
        return success_response(
            data=DealSerializer(deal).data,
            message='Deal updated successfully'
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        # Check if deal has active offers
        if instance.offers.filter(is_active=True).exists():
            return success_response(
                data={},
                message='Cannot delete deal with active offers. Deactivate offers first.',
                status_code=status.HTTP_400_BAD_REQUEST
            )
        self.perform_destroy(instance)
        return success_response(data={}, message='Deal deleted successfully')


# =============================================================================
# OFFERS VIEWS
# =============================================================================

@extend_schema_view(
    get=extend_schema(
        tags=['Offers'],
        summary='List all offers',
        description='Get a list of all offers. Optionally filter by active status, target type, or offer type.'
    ),
    post=extend_schema(
        tags=['Offers'],
        summary='Create a new offer',
        description='Create a new offer (percentage off or BOGO) for a menu item or deal. Admin only. Only one active offer allowed per target.'
    )
)
class OfferListCreateView(generics.ListCreateAPIView):
    """List all offers or create a new offer."""
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = Offer.objects.select_related('menu_item', 'deal')

        # Filter by active status
        is_active = self.request.query_params.get('active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')

        # Filter by target type
        target_type = self.request.query_params.get('target_type')
        if target_type:
            queryset = queryset.filter(target_type=target_type)

        # Filter by offer type
        offer_type = self.request.query_params.get('offer_type')
        if offer_type:
            queryset = queryset.filter(offer_type=offer_type)

        return queryset

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return OfferCreateUpdateSerializer
        return OfferSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = OfferSerializer(queryset, many=True)
        return success_response(data=serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = OfferCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        offer = serializer.save()
        return success_response(
            data=OfferSerializer(offer).data,
            message='Offer created successfully',
            status_code=status.HTTP_201_CREATED
        )


@extend_schema_view(
    get=extend_schema(
        tags=['Offers'],
        summary='Get offer details',
        description='Get details of a specific offer.'
    ),
    put=extend_schema(
        tags=['Offers'],
        summary='Update an offer',
        description='Update an existing offer. Admin only.'
    ),
    patch=extend_schema(
        tags=['Offers'],
        summary='Partially update an offer',
        description='Partially update an existing offer. Use this to toggle is_active. Admin only.'
    ),
    delete=extend_schema(
        tags=['Offers'],
        summary='Delete an offer',
        description='Delete an offer. Admin only.'
    )
)
class OfferDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete an offer."""
    permission_classes = [IsAdminOrReadOnly]
    queryset = Offer.objects.select_related('menu_item', 'deal')

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return OfferCreateUpdateSerializer
        return OfferSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = OfferSerializer(instance)
        return success_response(data=serializer.data)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = OfferCreateUpdateSerializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        offer = serializer.save()
        return success_response(
            data=OfferSerializer(offer).data,
            message='Offer updated successfully'
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return success_response(data={}, message='Offer deleted successfully')


@extend_schema(
    tags=['Offers'],
    summary='Calculate price with offer',
    description='''
    Calculate the effective price when an offer is applied.

    **Percentage Off:** `effective_price = base_price * (1 - discount_percentage / 100)`

    **BOGO (Buy 1 Get 1 Free):**
    - paid_quantity = ceil(quantity / 2)
    - free_quantity = quantity - paid_quantity
    - total_price = paid_quantity * base_price

    **Examples for BOGO:**
    - Order 1: Pay for 1, get 0 free → Total = 1 × base_price
    - Order 2: Pay for 1, get 1 free → Total = 1 × base_price
    - Order 3: Pay for 2, get 1 free → Total = 2 × base_price
    - Order 4: Pay for 2, get 2 free → Total = 2 × base_price
    ''',
    request=OfferCalculationSerializer,
    responses={200: OfferPriceResponseSerializer}
)
class CalculateOfferPriceView(APIView):
    """Calculate the effective price with an offer applied."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = OfferCalculationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        offer_id = serializer.validated_data['offer_id']
        quantity = serializer.validated_data['quantity']

        try:
            offer = Offer.objects.select_related('menu_item', 'deal').get(pk=offer_id)
        except Offer.DoesNotExist:
            return success_response(
                data={},
                message='Offer not found',
                status_code=status.HTTP_404_NOT_FOUND
            )

        if not offer.is_active:
            return success_response(
                data={},
                message='Offer is not active',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        base_price = offer.base_price
        total_without_offer = base_price * quantity

        if offer.offer_type == Offer.OfferType.PERCENTAGE_OFF:
            paid_quantity = quantity
            free_quantity = 0
            total_price = offer.calculate_price(quantity)
        else:  # BOGO
            paid_quantity = math.ceil(quantity / 2)
            free_quantity = quantity - paid_quantity
            total_price = base_price * paid_quantity

        savings = total_without_offer - total_price

        response_data = {
            'base_price': base_price,
            'quantity': quantity,
            'offer_type': offer.offer_type,
            'discount_percentage': offer.discount_percentage,
            'paid_quantity': paid_quantity,
            'free_quantity': free_quantity,
            'total_price': total_price,
            'savings': savings
        }

        return success_response(data=response_data)

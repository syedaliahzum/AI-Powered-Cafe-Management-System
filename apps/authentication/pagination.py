"""
Custom pagination classes for consistent API responses.
"""
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardResultsPagination(PageNumberPagination):
    """
    Standard pagination class that wraps results in success response format.

    Returns:
        {
            "status": "success",
            "data": {
                "count": total_count,
                "next": next_page_url,
                "previous": previous_page_url,
                "results": [...]
            }
        }

    Why: Maintains consistent API response format across paginated and non-paginated responses.
    """
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_paginated_response(self, data):
        """
        Wrap paginated response in success format.

        Why override: Standard DRF pagination returns raw {count, next, previous, results}
        but we need to wrap it in {"status": "success", "data": {...}} for consistency.
        """
        return Response({
            'status': 'success',
            'data': {
                'count': self.page.paginator.count,
                'next': self.get_next_link(),
                'previous': self.get_previous_link(),
                'results': data
            }
        })

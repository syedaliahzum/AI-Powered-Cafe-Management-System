from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def custom_exception_handler(exc, context):
    """
    Custom exception handler that returns standardized error responses.
    Format: {"status": "error", "message": "...", "code": "..."}
    """
    # Call DRF's default exception handler first
    response = exception_handler(exc, context)

    if response is not None:
        # Standardize error response format
        custom_response_data = {
            'status': 'error',
            'message': str(exc),
            'code': exc.__class__.__name__.upper(),
        }

        # Add detail if available
        if hasattr(exc, 'detail'):
            if isinstance(exc.detail, dict):
                custom_response_data['errors'] = exc.detail
            else:
                custom_response_data['message'] = str(exc.detail)

        response.data = custom_response_data

    return response


def success_response(data, message=None, status_code=status.HTTP_200_OK):
    """
    Helper function to return standardized success responses.
    Format: {"status": "success", "data": {...}}
    """
    response_data = {
        'status': 'success',
        'data': data
    }

    if message:
        response_data['message'] = message

    return Response(response_data, status=status_code)

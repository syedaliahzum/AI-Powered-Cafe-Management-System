from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAdminUser(BasePermission):
    """
    Permission class that only allows admin users.
    """

    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.is_admin


class IsAdminOrManager(BasePermission):
    """
    Permission class that allows admin and manager users.
    """

    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            (request.user.is_admin or request.user.is_manager)
        )


class IsAdminOrReadOnly(BasePermission):
    """
    Permission class that allows read-only access to all authenticated users,
    but only admin users can modify.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        # Read permissions for any authenticated user
        if request.method in SAFE_METHODS:
            return True

        # Write permissions only for admin
        return request.user.is_admin


class IsAdminOrManagerReadOnly(BasePermission):
    """
    Permission class that allows:
    - Admin: Full access
    - Manager: Read-only access
    - Employee: No access
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        # Admin has full access
        if request.user.is_admin:
            return True

        # Manager has read-only access
        if request.user.is_manager and request.method in SAFE_METHODS:
            return True

        return False

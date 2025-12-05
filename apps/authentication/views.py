from rest_framework import status, generics
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import User
from .serializers import (
    UserSerializer,
    UserCreateSerializer,
    LoginSerializer,
    ChangePasswordSerializer,
    AdminResetPasswordSerializer
)
from .utils import success_response
from .permissions import IsAdminUser


@extend_schema(tags=['Authentication'])
class LoginView(APIView):
    """
    User login endpoint.
    Returns user data and JWT tokens on successful authentication.
    """
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        return success_response(
            data=serializer.validated_data,
            message='Login successful',
            status_code=status.HTTP_200_OK
        )


@extend_schema(tags=['Authentication'])
class LogoutView(APIView):
    """
    User logout endpoint.
    Blacklists the refresh token.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get('refresh_token')
            if not refresh_token:
                return success_response(
                    data={},
                    message='Logged out successfully',
                    status_code=status.HTTP_200_OK
                )

            token = RefreshToken(refresh_token)
            token.blacklist()

            return success_response(
                data={},
                message='Logged out successfully',
                status_code=status.HTTP_200_OK
            )
        except Exception:
            return success_response(
                data={},
                message='Logged out successfully',
                status_code=status.HTTP_200_OK
            )


@extend_schema(tags=['Authentication'])
class CurrentUserView(APIView):
    """
    Get current authenticated user's profile.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return success_response(
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )


@extend_schema(tags=['Authentication'])
class ChangePasswordView(APIView):
    """
    Change password for authenticated user.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return success_response(
            data={},
            message='Password changed successfully',
            status_code=status.HTTP_200_OK
        )


@extend_schema_view(
    list=extend_schema(tags=['Users']),
    create=extend_schema(tags=['Users'])
)
class UserListCreateView(generics.ListCreateAPIView):
    """
    List all users or create a new user.
    Only admin can access this endpoint.
    """
    permission_classes = [IsAdminUser]
    queryset = User.objects.all().order_by('-date_joined')

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return UserCreateSerializer
        return UserSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        return success_response(
            data=UserSerializer(user).data,
            message='User created successfully',
            status_code=status.HTTP_201_CREATED
        )

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = UserSerializer(queryset, many=True)

        return success_response(
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )


@extend_schema_view(
    retrieve=extend_schema(tags=['Users']),
    update=extend_schema(tags=['Users']),
    partial_update=extend_schema(tags=['Users']),
    destroy=extend_schema(tags=['Users'])
)
class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a user.
    Only admin can access this endpoint.
    """
    permission_classes = [IsAdminUser]
    queryset = User.objects.all()
    serializer_class = UserSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)

        return success_response(
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        return success_response(
            data=serializer.data,
            message='User updated successfully',
            status_code=status.HTTP_200_OK
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Prevent deleting yourself
        if instance.id == request.user.id:
            return success_response(
                data={},
                message='Cannot delete your own account',
                status_code=status.HTTP_400_BAD_REQUEST
            )

        self.perform_destroy(instance)

        return success_response(
            data={},
            message='User deleted successfully',
            status_code=status.HTTP_200_OK
        )


@extend_schema(tags=['Users'])
class AdminResetPasswordView(APIView):
    """
    Admin endpoint to reset any user's password.
    No old password required - admin can set new password directly.
    """
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return success_response(
                data={},
                message='User not found',
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = AdminResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user.set_password(serializer.validated_data['new_password'])
        user.save()

        return success_response(
            data={},
            message=f'Password reset successfully for user {user.username}',
            status_code=status.HTTP_200_OK
        )

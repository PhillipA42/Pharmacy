from django.db.models import Q
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from drf_spectacular.utils import extend_schema
from rest_framework.throttling import ScopedRateThrottle

from pharmacies.serializers import OwnerPharmacyCreateSerializer

from .models import User
from .permissions import IsPlatformAdmin
from .serializers import (
    AdminUserSerializer,
    RegisterSerializer,
    PharmacyOwnerAccountSerializer,
    CustomerTokenObtainPairSerializer,
    SaaSTokenObtainPairSerializer,
    UserSerializer,
)


class SaaSTokenObtainPairView(TokenObtainPairView):
    """Authenticate user and return JWT pair with authorized workspace context."""

    serializer_class = SaaSTokenObtainPairSerializer


class CustomerTokenObtainPairView(TokenObtainPairView):
    """Authenticate a customer for pharmacy storefront purchases and tracking."""

    serializer_class = CustomerTokenObtainPairSerializer


class RegisterView(generics.CreateAPIView):
    """Endpoint to register a customer account."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "customer_registration"


class PharmacyOwnerAccountRegisterView(generics.CreateAPIView):
    """Register an owner account before collecting pharmacy information."""

    serializer_class = PharmacyOwnerAccountSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "pharmacy_registration"


class PharmacyOwnerRegisterView(generics.CreateAPIView):
    """Create a pharmacy workspace for the authenticated owner."""

    serializer_class = OwnerPharmacyCreateSerializer
    permission_classes = [permissions.IsAuthenticated]


class MeView(generics.RetrieveUpdateAPIView):
    """Retrieve or update the currently authenticated user's profile."""

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class AdminUserViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Platform administrator endpoint for listing and managing registered users."""

    serializer_class = AdminUserSerializer
    permission_classes = [IsPlatformAdmin]

    def get_queryset(self):
        queryset = User.objects.all().order_by("-date_joined")

        role = self.request.query_params.get("role")
        if role:
            queryset = queryset.filter(role=role.upper())

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(phone_number__icontains=search)
            )
        return queryset

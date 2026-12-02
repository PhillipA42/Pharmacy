from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q, Sum
from decimal import Decimal
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPlatformAdmin
from config.utils import parse_bool_param
from deliveries.models import Delivery
from orders.models import Customer, Order
from payments.models import Payment
from prescriptions.models import Prescription

from .analytics import pharmacy_activity, pharmacy_usage, workspace_report
from .mixins import TenantScopedViewSetMixin
from .models import Pharmacy, PharmacyStaff
from .permissions import IsWorkspaceMember, IsWorkspaceOwner
from .serializers import (
    AssignOwnerSerializer,
    PharmacySerializer,
    PharmacyStaffCreateSerializer,
    PharmacyStaffSerializer,
    PharmacyStaffUpdateSerializer,
    PharmacyStatusReasonSerializer,
    PlatformAnalyticsSerializer,
    PharmacyActivityQuerySerializer,
    PharmacyActivitySerializer,
    PlatformPharmacyCreateSerializer,
    PlatformPharmacyUpdateSerializer,
    PharmacyUsageSerializer,
    WorkspaceMembershipSerializer,
    WorkspaceProfileUpdateSerializer,
    WorkspaceReportQuerySerializer,
    WorkspaceReportSerializer,
)
from .services import (
    add_workspace_staff,
    assign_pharmacy_owner,
    provision_pharmacy,
    set_pharmacy_status,
    update_workspace_staff,
)
from .tenant import resolve_workspace_membership

User = get_user_model()


class PlatformPharmacyViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Platform-owner endpoints to provision, manage, activate, and suspend pharmacies."""

    permission_classes = [IsPlatformAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.action == "create":
            return PlatformPharmacyCreateSerializer
        if self.action in {"update", "partial_update"}:
            return PlatformPharmacyUpdateSerializer
        if self.action in {"suspend", "deactivate"}:
            return PharmacyStatusReasonSerializer
        if self.action == "assign_owner":
            return AssignOwnerSerializer
        return PharmacySerializer

    def get_queryset(self):
        queryset = Pharmacy.objects.select_related("owner", "created_by").prefetch_related(
            "staff_members"
        )

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())

        city = self.request.query_params.get("city")
        if city:
            queryset = queryset.filter(city__icontains=city)

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(license_number__icontains=search)
                | Q(owner__email__icontains=search)
                | Q(city__icontains=search)
            )
        return queryset

    @extend_schema(request=PlatformPharmacyCreateSerializer, responses=PharmacySerializer)
    def create(self, request, *args, **kwargs):
        serializer = PlatformPharmacyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        owner_user = data.pop("owner_id", None)
        owner_data = data.pop("owner_details", None)

        try:
            pharmacy = provision_pharmacy(
                created_by=request.user,
                owner_user=owner_user,
                owner_data=dict(owner_data) if owner_data else None,
                **data,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PharmacySerializer(pharmacy, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=PlatformPharmacyUpdateSerializer, responses=PharmacySerializer)
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = PlatformPharmacyUpdateSerializer(
            instance, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            PharmacySerializer(instance, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=None, responses=PharmacySerializer)
    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        """Activate a suspended or deactivated pharmacy workspace."""
        pharmacy = self.get_object()
        try:
            updated = set_pharmacy_status(pharmacy.id, new_status=Pharmacy.Status.ACTIVE)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PharmacySerializer(updated, context={"request": request}).data)

    @extend_schema(request=PharmacyStatusReasonSerializer, responses=PharmacySerializer)
    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        """Suspend an active pharmacy workspace."""
        pharmacy = self.get_object()
        serializer = PharmacyStatusReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = set_pharmacy_status(
                pharmacy.id,
                new_status=Pharmacy.Status.SUSPENDED,
                reason=serializer.validated_data["reason"],
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PharmacySerializer(updated, context={"request": request}).data)

    @extend_schema(request=PharmacyStatusReasonSerializer, responses=PharmacySerializer)
    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        """Deactivate a pharmacy workspace."""
        pharmacy = self.get_object()
        serializer = PharmacyStatusReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = set_pharmacy_status(
                pharmacy.id,
                new_status=Pharmacy.Status.DEACTIVATED,
                reason=serializer.validated_data["reason"],
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PharmacySerializer(updated, context={"request": request}).data)

    @extend_schema(request=AssignOwnerSerializer, responses=PharmacySerializer)
    @action(detail=True, methods=["post"], url_path="assign-owner")
    def assign_owner(self, request, pk=None):
        """Assign or transfer ownership of a pharmacy workspace."""
        pharmacy = self.get_object()
        serializer = AssignOwnerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = assign_pharmacy_owner(
                pharmacy.id,
                new_owner_id=serializer.validated_data["owner"].id,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PharmacySerializer(updated, context={"request": request}).data)

    @extend_schema(responses=PharmacyUsageSerializer)
    @action(detail=True, methods=["get"])
    def usage(self, request, pk=None):
        """Return workspace usage metrics for platform monitoring."""
        pharmacy = self.get_object()
        return Response(PharmacyUsageSerializer(pharmacy_usage(pharmacy)).data)

    @extend_schema(
        parameters=[PharmacyActivityQuerySerializer],
        responses=PharmacyActivitySerializer(many=True),
    )
    @action(detail=True, methods=["get"])
    def activity(self, request, pk=None):
        """Return recent operational activity summaries for a workspace."""
        pharmacy = self.get_object()
        query = PharmacyActivityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        events = pharmacy_activity(pharmacy, limit=query.validated_data["limit"])
        return Response(PharmacyActivitySerializer(events, many=True).data)


class PlatformAnalyticsView(APIView):
    """System-wide pharmacy and user metrics for the platform owner."""

    permission_classes = [IsPlatformAdmin]

    @extend_schema(responses=PlatformAnalyticsSerializer)
    def get(self, request):
        data = {
            "total_pharmacies": Pharmacy.objects.count(),
            "active_pharmacies": Pharmacy.objects.filter(
                status=Pharmacy.Status.ACTIVE
            ).count(),
            "suspended_pharmacies": Pharmacy.objects.filter(
                status=Pharmacy.Status.SUSPENDED
            ).count(),
            "deactivated_pharmacies": Pharmacy.objects.filter(
                status=Pharmacy.Status.DEACTIVATED
            ).count(),
            "total_users": User.objects.count(),
            "total_workspace_staff": PharmacyStaff.objects.filter(is_active=True).count(),
            "total_customers": Customer.objects.count(),
            "total_sales": Order.objects.count(),
            "completed_payments": Payment.objects.filter(
                status=Payment.Status.COMPLETED
            ).count(),
            "gross_revenue": Payment.objects.filter(
                status=Payment.Status.COMPLETED
            ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
            "total_prescriptions": Prescription.objects.count(),
            "total_deliveries": Delivery.objects.count(),
        }
        return Response(PlatformAnalyticsSerializer(data).data)


class MyWorkspacesView(generics.ListAPIView):
    """List active pharmacy workspaces the authenticated user belongs to."""

    serializer_class = WorkspaceMembershipSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PharmacyStaff.objects.none()
        return (
            PharmacyStaff.objects.select_related("pharmacy")
            .filter(
                user=self.request.user,
                is_active=True,
                pharmacy__status=Pharmacy.Status.ACTIVE,
            )
            .order_by("pharmacy__name")
        )


class CurrentWorkspaceView(generics.RetrieveUpdateAPIView):
    """Retrieve or update the active pharmacy workspace for the current request."""

    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method in {"PUT", "PATCH"}:
            return [IsWorkspaceOwner()]
        return [IsWorkspaceMember()]

    def get_serializer_class(self):
        if self.request.method in {"PUT", "PATCH"}:
            return WorkspaceProfileUpdateSerializer
        return PharmacySerializer

    def get_object(self):
        membership = resolve_workspace_membership(self.request)
        return membership.pharmacy

    @extend_schema(request=WorkspaceProfileUpdateSerializer, responses=PharmacySerializer)
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = WorkspaceProfileUpdateSerializer(
            instance, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(PharmacySerializer(instance, context={"request": request}).data)


class WorkspaceReportView(APIView):
    """Return sales and inventory reporting for the authenticated pharmacy owner."""

    permission_classes = [IsWorkspaceOwner]

    @extend_schema(
        parameters=[WorkspaceReportQuerySerializer],
        responses=WorkspaceReportSerializer,
    )
    def get(self, request):
        query = WorkspaceReportQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        pharmacy = resolve_workspace_membership(request).pharmacy
        report = workspace_report(pharmacy, days=query.validated_data["days"])
        return Response(WorkspaceReportSerializer(report).data)


class WorkspaceStaffViewSet(
    TenantScopedViewSetMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Manage staff members and roles within the active pharmacy workspace (owner only)."""

    queryset = PharmacyStaff.objects.all()
    permission_classes = [IsWorkspaceOwner]

    def get_serializer_class(self):
        if self.action == "create":
            return PharmacyStaffCreateSerializer
        if self.action in {"update", "partial_update"}:
            return PharmacyStaffUpdateSerializer
        return PharmacyStaffSerializer

    def get_queryset(self):
        queryset = super().get_queryset().select_related("user", "pharmacy")
        if getattr(self, "swagger_fake_view", False):
            return queryset

        role = self.request.query_params.get("role")
        if role:
            queryset = queryset.filter(role=role.upper())

        is_active = parse_bool_param(self.request.query_params.get("is_active"))
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(user__email__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
            )
        return queryset.order_by("role", "user__email")

    @extend_schema(request=PharmacyStaffCreateSerializer, responses=PharmacyStaffSerializer)
    def create(self, request, *args, **kwargs):
        serializer = PharmacyStaffCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            membership = add_workspace_staff(
                pharmacy=pharmacy,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PharmacyStaffSerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=PharmacyStaffUpdateSerializer, responses=PharmacyStaffSerializer)
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = PharmacyStaffUpdateSerializer(
            data=request.data,
            partial=kwargs.get("partial", False),
        )
        serializer.is_valid(raise_exception=True)
        pharmacy = self.get_current_pharmacy()

        try:
            updated = update_workspace_staff(
                instance.id,
                pharmacy=pharmacy,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(PharmacyStaffSerializer(updated).data, status=status.HTTP_200_OK)

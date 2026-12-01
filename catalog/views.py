from django.db.models import Q
from rest_framework import viewsets

from accounts.permissions import IsPharmacistOrAdminOrReadOnly, is_pharmacist_or_admin
from config.utils import parse_bool_param

from .models import Category, Medication
from .serializers import CategorySerializer, MedicationSerializer


class CategoryViewSet(viewsets.ModelViewSet):
    """Browse categories publicly; create/edit/delete restricted to pharmacists and admins."""

    serializer_class = CategorySerializer
    permission_classes = [IsPharmacistOrAdminOrReadOnly]

    def get_queryset(self):
        queryset = Category.objects.all()
        if not is_pharmacist_or_admin(self.request.user):
            queryset = queryset.filter(is_active=True)

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )
        return queryset


class MedicationViewSet(viewsets.ModelViewSet):
    """Browse medications publicly; create/edit/delete restricted to pharmacists and admins."""

    serializer_class = MedicationSerializer
    permission_classes = [IsPharmacistOrAdminOrReadOnly]

    def get_queryset(self):
        queryset = Medication.objects.select_related("category")
        if not is_pharmacist_or_admin(self.request.user):
            queryset = queryset.filter(is_active=True, category__is_active=True)
        else:
            is_active = parse_bool_param(self.request.query_params.get("is_active"))
            if is_active is not None:
                queryset = queryset.filter(is_active=is_active)

        category = self.request.query_params.get("category")
        if category:
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__slug=category)

        dosage_form = self.request.query_params.get("dosage_form")
        if dosage_form:
            queryset = queryset.filter(dosage_form=dosage_form.upper())

        requires_rx = parse_bool_param(
            self.request.query_params.get("requires_prescription")
        )
        if requires_rx is not None:
            queryset = queryset.filter(requires_prescription=requires_rx)

        search = self.request.query_params.get("q")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(generic_name__icontains=search)
                | Q(sku__icontains=search)
                | Q(manufacturer__icontains=search)
            )

        return queryset

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import MedicationAvailabilityView, StockBatchViewSet, StockMovementViewSet

app_name = "inventory"

router = DefaultRouter()
router.register("batches", StockBatchViewSet, basename="batch")
router.register("movements", StockMovementViewSet, basename="movement")

urlpatterns = [
    path("", include(router.urls)),
    path(
        "availability/<int:medication_id>/",
        MedicationAvailabilityView.as_view(),
        name="medication-availability",
    ),
]

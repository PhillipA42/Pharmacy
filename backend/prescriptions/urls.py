from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import PrescriptionDocumentView, PrescriptionViewSet

app_name = "prescriptions"

router = DefaultRouter()
router.register("", PrescriptionViewSet, basename="prescription")

urlpatterns = [
    path("<int:pk>/document/", PrescriptionDocumentView.as_view(), name="prescription-document"),
    path("", include(router.urls)),
]

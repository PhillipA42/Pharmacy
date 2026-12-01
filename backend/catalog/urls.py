from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, MedicationViewSet

app_name = "catalog"

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("medications", MedicationViewSet, basename="medication")

urlpatterns = [
    path("", include(router.urls)),
]

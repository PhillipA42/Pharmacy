from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import DeliveryViewSet

app_name = "deliveries"

router = DefaultRouter()
router.register("", DeliveryViewSet, basename="delivery")

urlpatterns = [
    path("", include(router.urls)),
]

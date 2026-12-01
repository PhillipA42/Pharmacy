from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CustomerViewSet, OrderViewSet

app_name = "orders"

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("", OrderViewSet, basename="order")

urlpatterns = [
    path("", include(router.urls)),
]

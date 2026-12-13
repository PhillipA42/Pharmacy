from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AdminUserViewSet,
    CustomerTokenObtainPairView,
    MeView,
    PharmacyOwnerRegisterView,
    PharmacyOwnerAccountRegisterView,
    RegisterView,
    SaaSTokenObtainPairView,
)

app_name = "accounts"

router = DefaultRouter()
router.register("users", AdminUserViewSet, basename="user")

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("register/owner/", PharmacyOwnerAccountRegisterView.as_view(), name="register-owner"),
    path(
        "pharmacies/",
        PharmacyOwnerRegisterView.as_view(),
        name="register-pharmacy",
    ),
    path("token/", SaaSTokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("customer/token/", CustomerTokenObtainPairView.as_view(), name="customer-token-obtain-pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("me/", MeView.as_view(), name="me"),
    path("", include(router.urls)),
]

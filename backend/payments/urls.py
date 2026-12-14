from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import MpesaAccountView, MpesaCallbackView, PaymentViewSet

app_name = "payments"

router = DefaultRouter()
router.register("", PaymentViewSet, basename="payment")

urlpatterns = [
    path("mpesa-account/", MpesaAccountView.as_view(), name="mpesa-account"),
    path("mpesa/callback/", MpesaCallbackView.as_view(), name="mpesa-callback"),
    path("", include(router.urls)),
]

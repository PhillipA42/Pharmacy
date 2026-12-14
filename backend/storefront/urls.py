from django.urls import path

from .views import (
    StorefrontDirectoryView,
    StorefrontDomainResolverView,
    StorefrontSummaryView,
    StoreOrderCreateView,
    StoreOrderMpesaRetryView,
    StoreMyOrdersView,
    StoreMyOrderCancelView,
    StoreOrderTrackView,
    StorePrescriptionView,
    StoreProductDetailView,
    StoreProductListView,
    StoreCategoryListView,
    StorefrontView,
)

app_name = "storefront"

urlpatterns = [
    path("directory/", StorefrontDirectoryView.as_view(), name="directory"),
    path("summary/", StorefrontSummaryView.as_view(), name="summary"),
    path("domain/resolve/", StorefrontDomainResolverView.as_view(), name="domain-resolve"),
    path("<slug:slug>/", StorefrontView.as_view(), name="storefront"),
    path("<slug:slug>/products/", StoreProductListView.as_view(), name="products"),
    path("<slug:slug>/categories/", StoreCategoryListView.as_view(), name="categories"),
    path("<slug:slug>/products/<slug:product_slug>/", StoreProductDetailView.as_view(), name="product-detail"),
    path("<slug:slug>/orders/", StoreOrderCreateView.as_view(), name="order-create"),
    path("<slug:slug>/orders/track/<uuid:token>/", StoreOrderTrackView.as_view(), name="order-track"),
    path("<slug:slug>/orders/track/<uuid:token>/mpesa/", StoreOrderMpesaRetryView.as_view(), name="order-mpesa-retry"),
    path("<slug:slug>/orders/mine/", StoreMyOrdersView.as_view(), name="my-orders"),
    path("<slug:slug>/orders/mine/<int:order_id>/cancel/", StoreMyOrderCancelView.as_view(), name="my-order-cancel"),
    path("<slug:slug>/prescriptions/", StorePrescriptionView.as_view(), name="prescriptions"),
]

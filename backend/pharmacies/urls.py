from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CurrentWorkspaceView,
    MyWorkspacesView,
    PlatformAnalyticsView,
    PlatformPharmacyViewSet,
    WorkspaceReportView,
    WorkspaceStaffViewSet,
)

app_name = "pharmacies"

platform_router = DefaultRouter()
platform_router.register("pharmacies", PlatformPharmacyViewSet, basename="platform-pharmacy")

workspace_router = DefaultRouter()
workspace_router.register("staff", WorkspaceStaffViewSet, basename="workspace-staff")

urlpatterns = [
    path("platform/", include(platform_router.urls)),
    path("platform/analytics/", PlatformAnalyticsView.as_view(), name="platform-analytics"),
    path("workspaces/mine/", MyWorkspacesView.as_view(), name="workspace-mine"),
    path("workspaces/current/", CurrentWorkspaceView.as_view(), name="workspace-current"),
    path("workspaces/report/", WorkspaceReportView.as_view(), name="workspace-report"),
    path("workspaces/", include(workspace_router.urls)),
]

from .tenant import resolve_workspace_membership


class TenantScopedViewSetMixin:
    """Enforce automatic pharmacy workspace filtering and server-side tenant assignment."""

    def get_current_pharmacy(self):
        pharmacy = getattr(self.request, "pharmacy", None)
        if pharmacy is None:
            membership = resolve_workspace_membership(self.request)
            pharmacy = membership.pharmacy
        return pharmacy

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        pharmacy = self.get_current_pharmacy()
        return queryset.filter(pharmacy=pharmacy)

    def perform_create(self, serializer):
        pharmacy = self.get_current_pharmacy()
        serializer.save(pharmacy=pharmacy)

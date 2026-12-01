from django.utils.text import slugify


def parse_bool_param(value: str | None) -> bool | None:
    """Parse an optional query string boolean parameter."""
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes"}:
        return True
    if normalized in {"0", "false", "no"}:
        return False
    return None


def generate_unique_slug(
    instance,
    source_value: str,
    scope_filters: dict | None = None,
) -> str:
    """Generate a unique slug for a model instance, optionally scoped by filters."""
    base_slug = slugify(source_value) or "item"
    model_class = instance.__class__
    slug = base_slug
    counter = 1
    filters = scope_filters or {}

    while (
        model_class.objects.filter(slug=slug, **filters)
        .exclude(pk=instance.pk)
        .exists()
    ):
        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug

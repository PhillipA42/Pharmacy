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

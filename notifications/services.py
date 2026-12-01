from django.contrib.auth import get_user_model

from .models import Notification

User = get_user_model()


def notify_user(
    *,
    recipient,
    notification_type: str,
    title: str,
    message: str,
    metadata: dict | None = None,
) -> Notification:
    """Create an in-app notification for a single user."""
    return Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        message=message,
        metadata=metadata or {},
    )


def notify_staff(
    *,
    notification_type: str,
    title: str,
    message: str,
    metadata: dict | None = None,
) -> list[Notification]:
    """Create an in-app notification for all active pharmacists and admins."""
    staff_users = User.objects.filter(
        is_active=True,
        role__in=[User.Role.PHARMACIST, User.Role.ADMIN],
    )
    payload = metadata or {}
    notifications = [
        Notification(
            recipient=user,
            notification_type=notification_type,
            title=title,
            message=message,
            metadata=payload,
        )
        for user in staff_users
    ]
    if not notifications:
        return []
    return Notification.objects.bulk_create(notifications)

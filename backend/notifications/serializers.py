from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for reading user notifications."""

    class Meta:
        model = Notification
        fields = (
            "id",
            "notification_type",
            "title",
            "message",
            "metadata",
            "is_read",
            "read_at",
            "created_at",
        )
        read_only_fields = fields


class UnreadCountSerializer(serializers.Serializer):
    """Response serializer for unread notification count."""

    unread_count = serializers.IntegerField()


class MarkAllReadSerializer(serializers.Serializer):
    """Response serializer for mark-all-read action."""

    updated = serializers.IntegerField()

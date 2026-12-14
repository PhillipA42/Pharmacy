import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


def _cipher():
    key = hashlib.sha256(
        f"pharmora:mpesa:{settings.SECRET_KEY}".encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(key))


class EncryptedTextField(models.TextField):
    description = "Text encrypted at rest using the Django SECRET_KEY"

    def from_db_value(self, value, expression, connection):
        if not value:
            return value
        try:
            return _cipher().decrypt(value.encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, ValueError) as exc:
            raise ImproperlyConfigured(
                "Unable to decrypt an M-Pesa credential. Check that SECRET_KEY "
                "has not changed since the credential was saved."
            ) from exc

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if not value:
            return value
        return _cipher().encrypt(value.encode("utf-8")).decode("ascii")

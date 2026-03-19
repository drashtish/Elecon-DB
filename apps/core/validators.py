"""
Custom password validators for Elecon HDB.
Implements complexity requirements and password expiry.
"""
import re
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class ComplexityValidator:
    """
    Require passwords to contain at least one uppercase letter,
    one lowercase letter, one digit, and one special character.
    """

    def __init__(self, min_uppercase=1, min_lowercase=1, min_digits=1, min_special=1):
        self.min_uppercase = min_uppercase
        self.min_lowercase = min_lowercase
        self.min_digits = min_digits
        self.min_special = min_special

    def validate(self, password, user=None):
        errors = []
        if len(re.findall(r'[A-Z]', password)) < self.min_uppercase:
            errors.append(
                _('Password must contain at least %(count)d uppercase letter(s).'),
            )
        if len(re.findall(r'[a-z]', password)) < self.min_lowercase:
            errors.append(
                _('Password must contain at least %(count)d lowercase letter(s).'),
            )
        if len(re.findall(r'[0-9]', password)) < self.min_digits:
            errors.append(
                _('Password must contain at least %(count)d digit(s).'),
            )
        if len(re.findall(r'[^A-Za-z0-9]', password)) < self.min_special:
            errors.append(
                _('Password must contain at least %(count)d special character(s).'),
            )
        if errors:
            raise ValidationError(
                errors,
                params={'count': 1},
            )

    def get_help_text(self):
        return _(
            'Your password must contain at least one uppercase letter, '
            'one lowercase letter, one digit, and one special character.'
        )

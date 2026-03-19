"""
Custom template filter for Indian numbering system formatting.
Usage: {{ value|indian_number }} or {{ value|indian_number:2 }}
Examples:
    1234       -> 1,234
    12345      -> 12,345
    123456     -> 1,23,456
    1234567    -> 12,34,567
    1234567.50 -> 12,34,567.50
"""
import re
from decimal import Decimal

from django import template

register = template.Library()


@register.filter(name='indian_number')
def indian_number(value, decimal_places=0):
    """
    Format a number using the Indian numbering system (lakhs, crores).
    Optional argument: number of decimal places (default 0).
    """
    if value is None or value == '':
        return ''

    try:
        decimal_places = int(decimal_places)
        num = Decimal(str(value))
    except (ValueError, TypeError, Exception):
        return value

    # Format with decimal places
    if decimal_places > 0:
        formatted = f'{num:.{decimal_places}f}'
    else:
        formatted = f'{num:.0f}'

    # Handle negative numbers
    negative = formatted.startswith('-')
    if negative:
        formatted = formatted[1:]

    # Split integer and decimal parts
    if '.' in formatted:
        int_part, dec_part = formatted.split('.')
    else:
        int_part = formatted
        dec_part = None

    # Apply Indian grouping: last 3 digits, then groups of 2
    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        # Group the remaining digits in pairs from right
        rest = re.sub(r'(\d)(?=(\d{2})+$)', r'\1,', rest)
        int_part = rest + ',' + last3
    # else: no formatting needed for <= 3 digits

    result = int_part
    if dec_part is not None:
        result += '.' + dec_part

    if negative:
        result = '-' + result

    return result

from django import template
from decimal import Decimal

register = template.Library()


@register.filter
def currency(value, symbol='€'):
    """Format a decimal as currency — all formatting in Python, not templates."""
    try:
        v = Decimal(str(value))
        formatted = f"{v:,.2f}".replace(',', ' ').replace('.', ',')
        return f"{formatted} {symbol}"
    except Exception:
        return f"0,00 {symbol}"


@register.filter
def abs_value(value):
    try:
        return abs(Decimal(str(value)))
    except Exception:
        return value


@register.simple_tag
def progress_width(value, total):
    """Return integer percentage for progress bar width."""
    try:
        v = Decimal(str(value))
        t = Decimal(str(total))
        if t == 0:
            return 0
        pct = int((v / t) * 100)
        return min(pct, 100)
    except Exception:
        return 0

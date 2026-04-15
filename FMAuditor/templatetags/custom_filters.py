from django import template

register = template.Library()


@register.filter
def divide(value, arg):
    """Divide value by arg; returns None on error or divide-by-zero."""
    try:
        return float(value) / float(arg)
    except (ValueError, ZeroDivisionError):
        return None


@register.filter
def humanize(value: str) -> str:
    """Convert underscore-separated strings to capitalised human-readable text."""
    return value.replace('_', ' ').capitalize()


@register.filter
def get_item(dictionary, key):
    """Access a dictionary value by key inside a template."""
    return dictionary.get(key, "")

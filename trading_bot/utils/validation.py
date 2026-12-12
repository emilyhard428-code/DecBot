"""Small input validation helpers."""


def parse_positive_number(text: str):
    """Return a positive float, or None if invalid."""
    try:
        value = float(text.strip())
    except (ValueError, TypeError):
        return None
    if value <= 0:
        return None
    return value


def parse_percent(text: str):
    """Return a float in (0, 100], or None if invalid."""
    value = parse_positive_number(text)
    if value is None or value > 100:
        return None
    return value

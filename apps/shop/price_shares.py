"""Five price shares calculated from the actual stored amounts in rials."""

COMPONENTS = (
    ("gold_value", "ارزش طلا"),
    ("wage", "اجرت"),
    ("commission", "حق‌العمل"),
    ("profit", "سود فروشنده"),
    ("vat", "مالیات"),
)


def price_shares(breakdown):
    """Allocate tenths of a percent by largest remainder so the legend totals 100%."""
    if not breakdown or breakdown.total <= 0:
        return []
    amounts = [getattr(breakdown, key) for key, _ in COMPONENTS]
    if any(value < 0 for value in amounts) or sum(amounts) != breakdown.total:
        return []
    quotients = [divmod(value * 1000, breakdown.total) for value in amounts]
    widths = [whole for whole, remainder in quotients]
    missing = 1000 - sum(widths)
    priority = sorted(range(len(amounts)), key=lambda i: quotients[i][1], reverse=True)
    for idx in priority[:missing]:
        widths[idx] += 1
    rows = []
    x = 1000
    for (key, label), width in zip(COMPONENTS, widths):
        x -= width
        # Keep decimal strings ASCII for SVG and localise only the visible text.
        percentage = f"{width // 10}.{width % 10}" if width % 10 else str(width // 10)
        rows.append({"key": key, "label": label, "width": width, "x": x, "percent": percentage})
    return rows

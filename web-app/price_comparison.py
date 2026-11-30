"""Validate optional USD prices and compare listed offers using exact cents."""

import re
from decimal import Decimal, InvalidOperation


def parse_price_cents(value):
    """Return integer cents for a positive price, or None for an empty input."""
    if value is None or not value.strip():
        return None
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,2})?", value):
        raise ValueError("Enter a positive price with at most two decimal places.")
    cents = int(Decimal(value) * 100)
    if cents <= 0:
        raise ValueError("Enter a price greater than zero.")
    return cents


def compare_prices(in_store_price_cents, offers):
    """Compare an entered price with valid listed offers; omit unavailable results."""
    if in_store_price_cents is None:
        return None
    prices = []
    for offer in offers or []:
        if not isinstance(offer, dict):
            continue
        try:
            price = Decimal(str(offer.get("price")))
        except InvalidOperation:
            continue
        if not price.is_finite() or price <= 0 or price > Decimal("9999999.99"):
            continue
        cents = price * 100
        if cents != cents.to_integral_value():
            continue
        prices.append(int(cents))
    if not prices:
        return None
    lowest = min(prices)
    return {
        "lowest_price_cents": lowest,
        "difference_cents": in_store_price_cents - lowest,
    }

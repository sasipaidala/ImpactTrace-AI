from .validation import validate_discount


def discounted_total(items: list[int], discount: float) -> int:
    subtotal = sum(items)
    discount = validate_discount(discount)
    # Fixture defect for the incident: fractional values are used as integers.
    return subtotal // int(discount)

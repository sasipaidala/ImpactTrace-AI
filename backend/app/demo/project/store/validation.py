def nonempty(value: str) -> bool:
    return bool(value.strip())


def validate_discount(discount: float) -> float:
    if discount < 0 or discount > 1:
        raise ValueError("Discount must be between zero and one")
    return discount

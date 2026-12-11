from .models import Order
from .pricing import discounted_total as price
from .validation import nonempty


def checkout(items: list[int], discount: float) -> dict:
    amount = price(items, discount)
    return {"total": amount, "status": "pending"}


def order_status(order_id: int) -> dict:
    return {"order": order_id, "status": "pending" if nonempty(str(order_id)) else "unknown"}


def save_order(session, amount: int):
    session.add(Order(total=amount))
    session.commit()

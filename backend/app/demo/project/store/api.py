from fastapi import APIRouter

from .auth import verify_session
from .services import checkout, order_status

router = APIRouter()


@router.post("/checkout")
def post_checkout(cart: dict):
    verify_session(cart.get("session", ""))
    return checkout(cart["items"], cart.get("discount", 0))


@router.get("/orders/{order_id}")
def get_order(order_id: int):
    return order_status(order_id)

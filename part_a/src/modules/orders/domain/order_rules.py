"""The rules about orders that hold for every brand, whatever its policy says."""

from src.modules.orders.domain.order_words import OrderStatus

_CHANGEABLE_STATUSES = (OrderStatus.PLACED, OrderStatus.PACKED, OrderStatus.SHIPPED)


def is_untrusted_order(status: str, total_bdt: int) -> bool:
    """Return whether the order's data cannot be relied on.

    Neither code nor a model decides anything about such an order. A human does. A new kind
    of bad data is added here and nowhere else.
    """

    return status == OrderStatus.UNKNOWN or total_bdt <= 0


def can_still_change(status: str) -> bool:
    """Return whether an order can be cancelled or sent to another address at all.

    No policy states this, and a policy that says nothing allows the action. So this is
    checked first. A customer who already has the item asks for a refund instead.
    """

    return status in _CHANGEABLE_STATUSES

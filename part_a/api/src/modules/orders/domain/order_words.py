"""The fixed words used to describe an order."""

from enum import StrEnum


class OrderStatus(StrEnum):
    PLACED = "placed"
    PACKED = "packed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    # The client's export left the status blank, so nobody knows the real one.
    UNKNOWN = "unknown"


class PaymentMethod(StrEnum):
    BKASH = "bkash"
    CARD = "card"
    CASH_ON_DELIVERY = "cod"


class OrderChangeOutcome(StrEnum):
    """What came of a request to cancel an order or change its address."""

    EXECUTED = "executed"
    REFUSED = "refused"
    NEEDS_HUMAN = "needs_human"
    # The customer has no such order. It may exist and belong to someone else.
    NOT_FOUND = "not_found"
    ALREADY_DONE = "already_done"

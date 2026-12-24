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


class ItemType(StrEnum):
    CLOTHING = "clothing"
    SAREE = "saree"
    ELECTRONICS = "electronics"
    FOOD = "food"


class PaymentMethod(StrEnum):
    BKASH = "bkash"
    CARD = "card"
    CASH_ON_DELIVERY = "cod"

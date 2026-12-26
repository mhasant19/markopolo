"""The fixed sentences customers get, in each language.

Code fills them in, so a reply about an order can only state what the database says.
"""

from enum import StrEnum

from src.modules.agent.application.intent import Language
from src.modules.orders.domain.order_words import OrderStatus


class TemplateName(StrEnum):
    ORDER_STATUS = "order_status"
    ORDER_LIST = "order_list"
    ORDER_NOT_FOUND = "order_not_found"
    WHICH_ORDER = "which_order"
    # Stands in place of a status, for an untrusted order in a list.
    ORDER_BEING_CHECKED = "order_being_checked"

    CANCEL_DONE = "cancel_done"
    CANCEL_REFUSED = "cancel_refused"
    ALREADY_CANCELLED = "already_cancelled"

    ADDRESS_CHANGED = "address_changed"
    ADDRESS_REFUSED = "address_refused"
    ADDRESS_MISSING = "address_missing"

    REFUND_PENDING_APPROVAL = "refund_pending_approval"
    REFUND_AUTO_APPROVED = "refund_auto_approved"
    REFUND_ALREADY_REQUESTED = "refund_already_requested"
    REFUND_REFUSED = "refund_refused"
    REFUND_NOT_DELIVERED = "refund_not_delivered"

    NEEDS_HUMAN = "needs_human"
    HANDOVER_OPENED = "handover_opened"
    LATE_MESSAGE = "late_message"
    OTHER_HELP = "other_help"
    SOMETHING_WENT_WRONG = "something_went_wrong"
    # The message may not be stored, so no team member can be promised.
    SEND_AGAIN = "send_again"


# The blanks are: order_id, item, status, amount (in BDT) and orders (the list of orders).
_ENGLISH = {
    TemplateName.ORDER_STATUS: "Your order {order_id} ({item}) is {status}.",
    TemplateName.ORDER_LIST: "Your orders:\n{orders}",
    TemplateName.ORDER_NOT_FOUND: (
        "We could not find that order under your phone number. Please check the order number."
    ),
    TemplateName.WHICH_ORDER: "Which order do you mean? Please send the order number.",
    TemplateName.ORDER_BEING_CHECKED: "we are checking this order",
    TemplateName.CANCEL_DONE: "Your order {order_id} ({item}) is cancelled.",
    TemplateName.CANCEL_REFUSED: (
        "We cannot cancel your order {order_id} ({item}). It is {status}."
    ),
    TemplateName.ALREADY_CANCELLED: "Your order {order_id} ({item}) was already cancelled.",
    TemplateName.ADDRESS_CHANGED: "The address of your order {order_id} ({item}) is changed.",
    TemplateName.ADDRESS_REFUSED: (
        "We cannot change the address of your order {order_id} ({item}). It is {status}."
    ),
    TemplateName.ADDRESS_MISSING: "Please send the full new address for your order.",
    TemplateName.REFUND_PENDING_APPROVAL: (
        "We received your refund request of BDT {amount} for order {order_id} ({item}). "
        "It is waiting for approval, and a team member will reply."
    ),
    TemplateName.REFUND_AUTO_APPROVED: (
        "Your refund of BDT {amount} for order {order_id} ({item}) is approved. "
        "We are sending the money."
    ),
    TemplateName.REFUND_ALREADY_REQUESTED: (
        "We already have a refund request for order {order_id} ({item}). "
        "You do not need to ask again."
    ),
    TemplateName.REFUND_REFUSED: (
        "Our policy does not allow a refund for order {order_id} ({item})."
    ),
    TemplateName.REFUND_NOT_DELIVERED: (
        "Order {order_id} ({item}) is not delivered, so we cannot refund it. It is {status}."
    ),
    TemplateName.NEEDS_HUMAN: "We need to check this first. A team member will reply to you.",
    TemplateName.HANDOVER_OPENED: (
        "We passed your message to our team. A team member will reply to you."
    ),
    TemplateName.LATE_MESSAGE: (
        "This message reached us after a newer one from you, so we did not act on it. "
        "A team member will reply to you."
    ),
    TemplateName.OTHER_HELP: (
        "We can help with order status, cancelling, address changes, refunds and our policy. "
        "What do you need?"
    ),
    TemplateName.SOMETHING_WENT_WRONG: (
        "Something went wrong on our side. A team member will reply to you."
    ),
    TemplateName.SEND_AGAIN: (
        "We could not answer your message right now. Please send it again in a few minutes."
    ),
}

_BANGLISH = {
    TemplateName.ORDER_STATUS: "Apnar order {order_id} ({item}) er status: {status}.",
    TemplateName.ORDER_LIST: "Apnar order gulo:\n{orders}",
    TemplateName.ORDER_NOT_FOUND: (
        "Apnar phone number e ei order ta pawa jayni. Order number ta abar check korun."
    ),
    TemplateName.WHICH_ORDER: "Kon order er kotha bolchen? Order number ta pathan.",
    TemplateName.ORDER_BEING_CHECKED: "order ta amra check korchi",
    TemplateName.CANCEL_DONE: "Apnar order {order_id} ({item}) cancel kora hoyeche.",
    TemplateName.CANCEL_REFUSED: (
        "Apnar order {order_id} ({item}) cancel kora jabe na. Order er status: {status}."
    ),
    TemplateName.ALREADY_CANCELLED: "Apnar order {order_id} ({item}) age thekei cancel kora ache.",
    TemplateName.ADDRESS_CHANGED: "Apnar order {order_id} ({item}) er address change hoyeche.",
    TemplateName.ADDRESS_REFUSED: (
        "Apnar order {order_id} ({item}) er address change kora jabe na. Order er status: {status}."
    ),
    TemplateName.ADDRESS_MISSING: "Order er notun address ta puro likhe pathan.",
    TemplateName.REFUND_PENDING_APPROVAL: (
        "Order {order_id} ({item}) er BDT {amount} refund request peyechi. "
        "Eta approval er opekkhay ache, amader team er ekjon apnake janabe."
    ),
    TemplateName.REFUND_AUTO_APPROVED: (
        "Order {order_id} ({item}) er BDT {amount} refund approve hoyeche. Taka pathano hocche."
    ),
    TemplateName.REFUND_ALREADY_REQUESTED: (
        "Order {order_id} ({item}) er refund request age thekei ache. Abar request korte hobe na."
    ),
    TemplateName.REFUND_REFUSED: (
        "Amader policy onujayi order {order_id} ({item}) er refund deya jabe na."
    ),
    TemplateName.REFUND_NOT_DELIVERED: (
        "Order {order_id} ({item}) deliver hoyni, tai refund deya jabe na. "
        "Order er status: {status}."
    ),
    TemplateName.NEEDS_HUMAN: (
        "Eta amader age check korte hobe. Amader team er ekjon apnake reply debe."
    ),
    TemplateName.HANDOVER_OPENED: (
        "Apnar message amader team ke diyechi. Team er ekjon apnake reply debe."
    ),
    TemplateName.LATE_MESSAGE: (
        "Ei message ta apnar porer message er pore eseche, tai eta onujayi kichu kora hoyni. "
        "Amader team er ekjon apnake reply debe."
    ),
    TemplateName.OTHER_HELP: (
        "Order status, cancel, address change, refund ar policy niye amra help korte pari. "
        "Apnar ki dorkar?"
    ),
    TemplateName.SOMETHING_WENT_WRONG: (
        "Amader dike ekta somossa hoyeche. Amader team er ekjon apnake reply debe."
    ),
    TemplateName.SEND_AGAIN: (
        "Ei muhurte amra apnar message er uttor dite parini. Kichukkhon por abar pathan."
    ),
}

_BANGLA = {
    TemplateName.ORDER_STATUS: "আপনার অর্ডার {order_id} ({item}) এর অবস্থা: {status}।",
    TemplateName.ORDER_LIST: "আপনার অর্ডারগুলো:\n{orders}",
    TemplateName.ORDER_NOT_FOUND: ("আপনার ফোন নম্বরে এই অর্ডারটি পাওয়া যায়নি। অর্ডার নম্বরটি আবার দেখে নিন।"),
    TemplateName.WHICH_ORDER: "কোন অর্ডারের কথা বলছেন? অর্ডার নম্বরটি পাঠান।",
    TemplateName.ORDER_BEING_CHECKED: "অর্ডারটি আমরা যাচাই করছি",
    TemplateName.CANCEL_DONE: "আপনার অর্ডার {order_id} ({item}) বাতিল করা হয়েছে।",
    TemplateName.CANCEL_REFUSED: (
        "আপনার অর্ডার {order_id} ({item}) বাতিল করা যাবে না। অর্ডারের অবস্থা: {status}।"
    ),
    TemplateName.ALREADY_CANCELLED: "আপনার অর্ডার {order_id} ({item}) আগেই বাতিল করা হয়েছে।",
    TemplateName.ADDRESS_CHANGED: "আপনার অর্ডার {order_id} ({item}) এর ঠিকানা বদলানো হয়েছে।",
    TemplateName.ADDRESS_REFUSED: (
        "আপনার অর্ডার {order_id} ({item}) এর ঠিকানা বদলানো যাবে না। অর্ডারের অবস্থা: {status}।"
    ),
    TemplateName.ADDRESS_MISSING: "অর্ডারের নতুন ঠিকানাটি সম্পূর্ণ লিখে পাঠান।",
    TemplateName.REFUND_PENDING_APPROVAL: (
        "অর্ডার {order_id} ({item}) এর {amount} টাকা রিফান্ডের অনুরোধ পেয়েছি। "
        "এটি অনুমোদনের অপেক্ষায় আছে, আমাদের টিমের একজন আপনাকে জানাবেন।"
    ),
    TemplateName.REFUND_AUTO_APPROVED: (
        "অর্ডার {order_id} ({item}) এর {amount} টাকা রিফান্ড অনুমোদিত হয়েছে। টাকা পাঠানো হচ্ছে।"
    ),
    TemplateName.REFUND_ALREADY_REQUESTED: (
        "অর্ডার {order_id} ({item}) এর রিফান্ডের অনুরোধ আগে থেকেই আছে। আবার অনুরোধ করতে হবে না।"
    ),
    TemplateName.REFUND_REFUSED: (
        "আমাদের নীতিমালা অনুযায়ী অর্ডার {order_id} ({item}) এর রিফান্ড দেওয়া যাবে না।"
    ),
    TemplateName.REFUND_NOT_DELIVERED: (
        "অর্ডার {order_id} ({item}) ডেলিভারি হয়নি, তাই রিফান্ড দেওয়া যাবে না। অর্ডারের অবস্থা: {status}।"
    ),
    TemplateName.NEEDS_HUMAN: ("বিষয়টি আমাদের আগে যাচাই করতে হবে। আমাদের টিমের একজন আপনাকে উত্তর দেবেন।"),
    TemplateName.HANDOVER_OPENED: ("আপনার মেসেজ আমাদের টিমকে দিয়েছি। টিমের একজন আপনাকে উত্তর দেবেন।"),
    TemplateName.LATE_MESSAGE: (
        "এই মেসেজটি আপনার পরের মেসেজের পরে এসেছে, তাই এটি অনুযায়ী কিছু করা হয়নি। "
        "আমাদের টিমের একজন আপনাকে উত্তর দেবেন।"
    ),
    TemplateName.OTHER_HELP: (
        "অর্ডারের অবস্থা, বাতিল, ঠিকানা বদল, রিফান্ড ও নীতিমালা নিয়ে আমরা সাহায্য করতে পারি। আপনার কী দরকার?"
    ),
    TemplateName.SOMETHING_WENT_WRONG: (
        "আমাদের দিকে একটি সমস্যা হয়েছে। আমাদের টিমের একজন আপনাকে উত্তর দেবেন।"
    ),
    TemplateName.SEND_AGAIN: ("এই মুহূর্তে আমরা আপনার মেসেজের উত্তর দিতে পারিনি। কিছুক্ষণ পর আবার পাঠান।"),
}

_TEMPLATES = {
    Language.ENGLISH: _ENGLISH,
    Language.BANGLISH: _BANGLISH,
    Language.BANGLA: _BANGLA,
}

# `unknown` has no words on purpose. An order with that status is never described.
_BANGLA_STATUS_WORDS = {
    OrderStatus.PLACED: "অর্ডার নেওয়া হয়েছে",
    OrderStatus.PACKED: "প্যাক করা হয়েছে",
    OrderStatus.SHIPPED: "পাঠানো হয়েছে",
    OrderStatus.DELIVERED: "ডেলিভারি হয়েছে",
    OrderStatus.CANCELLED: "বাতিল হয়েছে",
}


def render_reply(name: TemplateName, language: Language, **blanks: str) -> str:
    """Fill in one sentence. Blanks that the sentence does not use are ignored."""

    return _TEMPLATES[language][name].format(**blanks)


def describe_status(status: OrderStatus, language: Language) -> str:
    """Return the word for a status. Banglish uses the English words, as customers do."""

    return _BANGLA_STATUS_WORDS[status] if language == Language.BANGLA else status.value

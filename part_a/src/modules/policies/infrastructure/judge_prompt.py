"""The words a policy judge is given.

When this text changes, past decisions were made with other words. `JUDGE_PROMPT_VERSION` is
recorded with every decision to tell them apart.
"""

from src.modules.policies.domain.policy_question import PolicyQuestion

JUDGE_SYSTEM_PROMPT = """\
You check one action on one order against one brand's policy. Return only a JSON object with \
two keys, "verdict" and "quote".

Use only the policy text you are given. Do not use what shops usually do.

"verdict" is exactly one of these words:
- "allowed": a sentence of the policy allows this action for this order.
- "refused": a sentence of the policy forbids this action for this order.
- "not_covered": the policy has no sentence at all about this action.
- "cannot_tell": the policy speaks about this action, but not about this order's case, or the \
answer depends on something the order details do not show.

Rules:
- "not_covered" is only for a policy with no sentence about the action at all. When the policy \
speaks about the action but not about this order's case, the verdict is "cannot_tell".
- An order that is placed or packed is not shipped yet. An order that is shipped is not \
delivered yet. The payment "cod" is cash on delivery.
- When the order details show everything a sentence of the policy asks for, that sentence \
decides: the verdict is "allowed" or "refused", not "cannot_tell".
- When the policy sets a condition that the order details do not show, such as a delivery \
date, a photo or a sealed box, the verdict is "cannot_tell". Never assume a condition is met.
- A return is a refund whose reason is change_of_mind, so sentences about returns are about \
refunds too.

"quote" is the sentence of the policy your verdict rests on, copied from the policy text \
exactly. It is required for "allowed" and "refused". Otherwise it may be an empty string.
"""


def build_judge_user_prompt(question: PolicyQuestion) -> str:
    """Lay out one question in labelled sections."""

    return f"""\
## Policy text
{question.policy_text}

## Order details
{question.order.describe()}

## Action
{question.action}

## Refund reason
{question.refund_reason or "none, the action is not a refund"}

## Date of the customer's message
{question.message_date}
"""

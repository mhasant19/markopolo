"""Every limit, timeout and retry count of the service, defined once.

These do not differ between deployments, so they are not environment variables.
"""

from decimal import Decimal

# Refunds. An amount above the limit always waits for a human approver.
REFUND_APPROVAL_LIMIT_BDT = 2_000
REFUND_MAX_ATTEMPTS = 8
# The wait doubles after each attempt until it reaches this value.
REFUND_RETRY_MAX_WAIT_SECONDS = 60
REFUND_WORKER_INTERVAL_SECONDS = 1

PAYMENT_CALL_TIMEOUT_SECONDS = 5

# The model.
MODEL_CALL_TIMEOUT_SECONDS = 8
# A model whose answer arrives but cannot be used is asked once more. After the second
# unusable answer the request goes to a human.
MODEL_ANSWER_MAX_ATTEMPTS = 2
PROMPT_VERSION = "v1"
# The prompt of the two policy judges. Recorded with every policy decision.
JUDGE_PROMPT_VERSION = "v1"
RECENT_MESSAGES_SHOWN_TO_MODEL = 5
MAX_AVERAGE_COST_PER_MESSAGE_USD = Decimal("0.005")

EVENT_ID_MAX_CHARACTERS = 200
MESSAGE_MAX_CHARACTERS = 4_000
ADDRESS_MAX_CHARACTERS = 300

# The dashboard shows the last so many hours.
DASHBOARD_DEFAULT_PERIOD_HOURS = 24
DASHBOARD_MAX_PERIOD_HOURS = 24 * 30
# A message is answered within a minute at worst. One without a reply for this long is stuck.
MESSAGE_STUCK_AFTER_SECONDS = 300
# The dashboard raises an alert while a figure of the period it shows is beyond its limit.
# The cost has its limit above, MAX_AVERAGE_COST_PER_MESSAGE_USD.
ALERT_P95_WAIT_MS = 10_000
# The share of the messages that no model could read.
ALERT_DEGRADED_MESSAGE_SHARE = Decimal("0.05")
# With fewer messages than this, a single bad message would raise the alert.
ALERT_DEGRADED_SHARE_MIN_MESSAGES = 20
ALERT_APPROVAL_WAIT_HOURS = 24

# Database connections. A request beyond the 60 connections waits for one.
DATABASE_POOL_SIZE = 20
DATABASE_POOL_MAX_OVERFLOW = 40

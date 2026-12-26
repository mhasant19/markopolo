# Load test

Written by `uv run python -m evaluation.load_test` on 2026-12-25 13:30 UTC.
The models are stand-ins that take one second per call. A message needs one or two rounds of calls.

| Measure | Value |
| --- | --- |
| Messages sent at the same moment | 50 (20 are copies) |
| Errors | 0 |
| Average latency | 1.99 s |
| 95th percentile latency | 2.44 s |

| Check | Result |
| --- | --- |
| Every message is answered | passed |
| A copy gets the same reply as its original | passed |
| Each event has one action | passed |
| Two approvals at once: one succeeds, one gets 409 | passed |
| No order is refunded twice, and every approved refund is paid | passed |

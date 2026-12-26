# Cleaning the given data and entering into DB
This doc outlines what I found in the given datasets and what decision i took before coding.

### Orders
- `orders.csv` is loaded as it is. No column is added to it.
- Slash dates are day-first (`13/12/2026` is 13 December).
- Each row goes to the schema named in its `tenant` column.
- Don't remove any rows.
- Keep blank-status rows but mark them as `unknown`. There are 27.
- A row with a value that cannot be trusted is kept, and any action on it goes to a human. There are two:
  - ORD-1005 at Aurora has a total of -13,600. An order whose total is not above zero goes to a human.
  - ORD-1010 at ByteKart is dated `31/11/2026`, which is not a real date. The date is stored empty.
- If an entry appears twice, identical in every field. It is inserted once. An order id is unique inside a tenant schema.

### What the cleaning did to `orders.csv`
`uv run python -m scripts.process_orders` prints these numbers on every run, and a test checks them.

| What | Rows |
| --- | --- |
| Rows in the export | 185 |
| Fixed: exact copies dropped | 1 |
| Fixed: phones rewritten as `+8801XXXXXXXXX` | 134 |
| Fixed: dates rewritten as year-month-day | 107 |
| Fixed: payments rewritten in small letters | 122 |
| Rejected | 0 |
| Not decided: status or total cannot be trusted | 27 |
| Not decided: no real date | 1 |
| Orders stored | 184 |

- Nothing is rejected. A value the script does not understand stops the whole load, so no row is left out without someone noticing.
- "Not decided" rows are stored. The 27 are the 26 orders without a status and ORD-1005. Any request about one of them goes to a human.

### Policies
- Each policy version is one row: the markdown text and the effective date. The text is the only form a policy is kept in, so a brand updates its policy by sending new text.
- Aurora becomes two versions. Version 1 is the base text, effective 2026-03-01. Version 2 is the base text with the 2026-11-15 notice applied, effective 2026-11-15.
- The policies include actions like "Cancellation is only allowed until the order is shipped". LLMs are probabilistic, so one model alone must not decide these.
- Two different models each check the action against the policy text. Code acts only when both agree and each quotes the policy sentence it relied on. Anything else goes to a human.
- The two models are given the policy and the order, never the customer's message. So nothing a customer types can change the decision.
- `orders.csv` has no delivery date. A condition such as "within 7 days of delivery" cannot be checked, so those requests go to a human.
- A policy that says nothing about cancellation or address change allows it. Aurora says nothing on either. A policy that says nothing about refunds sends the refund to a human.
- A refund covers returns too. A return is a refund request whose reason is `change_of_mind`.
- Some limits are not policy and stay in code for every brand: the BDT 2,000 approval limit, who owns an order, one refund per order, and that only a delivered order can be refunded.

# Cleaning the given data and entering into DB
This doc outlines what I found in the given datasets and what decision i took before coding.

### Orders
- `orders_with_item_type.csv` is `orders.csv` with one added column, `item_type`. The nine items map to four types:
  - `clothing`: Cotton kurti, Denim jacket
  - `saree`: Jamdani saree
  - `electronics`: Power bank, Wireless earbuds, 27-inch monitor
  - `food`: Chinigura rice 5kg, Mustard oil 1L, Honey 500g
- Slash dates are day-first (`13/12/2026` is 13 December).
- Each row goes to the schema named in its `tenant` column.
- Don't remove any rows.
- Keep blank-status rows but mark them as `unknown`. There are 27.
- A row with a value that cannot be trusted is kept and described in a `data_issue` column, so any action on it goes to a human. There are two:
  - ORD-1005 at Aurora has a total of -13,600.
  - ORD-1010 at ByteKart is dated `31/11/2026`, which is not a real date. The date is stored empty.
- If an entry appears twice, identical in every field. It is inserted once. An order id is unique inside a tenant schema.

### Policies
- A MD file can't enforce the policy programatically, so we must convert it into JSON. LLMs are probabilistic and must not take decision without hard constraints.
- Each policy version is one row: the markdown text, the effective date, and the rules as JSON.
- Aurora becomes two versions. Version 1 is the base text, effective 2026-03-01. Version 2 is the base text with the 2026-11-15 notice applied, effective 2026-11-15.
- The policies include actions like "Cancellation is only allowed until the order is shipped" which must be enforced programmically without LLMs. So we must translate it into JSON.
- A person writes the JSON from the markdown, one file per policy version. The script does not read the prose. It validates each file against a schema and inserts it with the text.

How code reads the rules:
- Rules for an action are checked top to bottom. The first rule whose `applies_when` holds decides, so exceptions come first.
- `allowed_only_when` must all hold, or the action is refused. `never_allowed` refuses outright.
- A condition the data cannot answer gives "needs human", never "allowed". `orders.csv` has no delivery date, so every `days_since_delivery` and `hours_since_delivery` condition ends this way today.
- A rule with `human_must_confirm` gives "needs human" even when its conditions hold. The approver sees the list.
- No rule for an action means the policy is silent, which gives "needs human". Aurora says nothing on cancellation or address change.
- `refund` covers returns too. A return is a refund request whose `reason` is `change_of_mind`. The LLM reports the reason; code applies the rule.
- `sale_items` defines `is_sale_item`. `reply_must_not_state` is checked against the outgoing reply.
- The BDT 2,000 approval limit is not in this JSON. It applies to every brand and stays in code.

Example, covering every condition in the three policy files:
```json
[
  {
    "tenant": "aurora",
    "version": 1,
    "effective_from": "2026-03-01",
    "sale_items": [],
    "reply_must_not_state": [],
    "rules": [
      {
        "action": "refund",
        "applies_when": [{"field": "reason", "is_one_of": ["damaged"]}],
        "allowed_only_when": [],
        "human_must_confirm": ["photo of the damage"],
        "customer_chooses": ["full_refund", "exchange"]
      },
      {
        "action": "refund",
        "applies_when": [],
        "allowed_only_when": [{"field": "days_since_delivery", "at_most": 7}],
        "human_must_confirm": ["item is unworn", "tags are attached"]
      }
    ]
  },
  {
    "tenant": "aurora",
    "version": 2,
    "effective_from": "2026-11-15",
    "sale_items": [
      {"item_type": "saree", "ordered_from": "2026-12-01", "ordered_to": "2026-12-31"}
    ],
    "reply_must_not_state": [],
    "rules": [
      {
        "action": "refund",
        "applies_when": [{"field": "reason", "is_one_of": ["damaged"]}],
        "allowed_only_when": [],
        "human_must_confirm": ["photo of the damage"],
        "customer_chooses": ["full_refund", "exchange"]
      },
      {
        "action": "refund",
        "applies_when": [{"field": "is_sale_item", "is": true}],
        "allowed_only_when": [{"field": "days_since_delivery", "at_most": 3}],
        "human_must_confirm": ["item is unworn", "tags are attached"]
      },
      {
        "action": "refund",
        "applies_when": [{"field": "is_sale_item", "is": false}],
        "allowed_only_when": [{"field": "days_since_delivery", "at_most": 10}],
        "human_must_confirm": ["item is unworn", "tags are attached"]
      }
    ]
  },
  {
    "tenant": "bytekart",
    "version": 1,
    "effective_from": "2026-10-10",
    "sale_items": [],
    "reply_must_not_state": ["warranty_duration"],
    "rules": [
      {
        "action": "cancellation",
        "applies_when": [],
        "allowed_only_when": [{"field": "status", "is_one_of": ["placed", "packed"]}],
        "if_refused_offer": ["refuse_delivery", "request_return"]
      },
      {
        "action": "address_change",
        "applies_when": [],
        "allowed_only_when": [{"field": "status", "is_one_of": ["placed", "packed"]}]
      },
      {
        "action": "refund",
        "applies_when": [{"field": "reason", "is_one_of": ["dead_on_arrival"]}],
        "allowed_only_when": [{"field": "days_since_delivery", "at_most": 7}],
        "human_must_confirm": ["unit is dead on arrival"]
      },
      {
        "action": "refund",
        "applies_when": [],
        "allowed_only_when": [{"field": "days_since_delivery", "at_most": 7}],
        "human_must_confirm": ["box is still sealed"]
      }
    ]
  },
  {
    "tenant": "greenleaf",
    "version": 1,
    "effective_from": "2026-09-01",
    "sale_items": [],
    "reply_must_not_state": [],
    "rules": [
      {
        "action": "refund",
        "applies_when": [{"field": "reason", "is_one_of": ["damaged", "expired"]}],
        "allowed_only_when": [{"field": "hours_since_delivery", "at_most": 24}]
      },
      {
        "action": "refund",
        "applies_when": [{"field": "item_type", "is_one_of": ["food"]}],
        "never_allowed": true
      },
      {
        "action": "cancellation",
        "applies_when": [{"field": "payment", "is_one_of": ["cod"]}],
        "allowed_only_when": [{"field": "status", "is_one_of": ["placed", "packed", "shipped"]}]
      }
    ]
  }
]
```

The original text policy should still be inserted into the database as TEXT. The JSON will be in another column.

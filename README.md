# Support agent for three brands

A service that answers the order messages of Aurora, ByteKart and GreenLeaf in Bangla, English
and Banglish, with a small web app to try it. It looks up orders, cancels them, changes addresses,
takes refund requests, and hands over to a human when it is not sure.

A model only says what the customer wants. Code picks the brand and the customer from the event,
never from the text, and code decides what happens. Two different models must agree, and quote the
brand's policy, before a change that the policy covers is made.

The service is live at **https://45-32-112-182.sslip.io**. The web app opens there, and the API
answers at the same address.

| Folder | What is in it |
| --- | --- |
| `part_a/api/` | The service: FastAPI and PostgreSQL |
| `part_a/web/` | The web app: React |
| `part_a/deploy/` | The Dockerfiles and compose files of both, for development and production |
| `task/` | The assignment and the client's data |

## How a message is decided

```mermaid
flowchart TD
    M[Customer message] -->|CustomerMessage| L1[LLM 1 reads what the customer wants]
    L1 -->|IntentReading| C{Code checks who owns the order and if the request is possible}
    C -->|Question or order lookup| A[Answer it]
    C -->|Not possible| N[Refuse and say so]
    C -->|Not sure| H[A human decides]
    C -->|Change or refund as PolicyQuestion| J1[LLM 2 judges it by the policy]
    C -->|Change or refund as PolicyQuestion| J2[LLM 3 judges it by the policy]
    J1 -->|JudgeResult| V{Code compares the two answers}
    J2 -->|JudgeResult| V
    V -->|PolicyDecision refused| N
    V -->|PolicyDecision needs human| H
    V -->|PolicyDecision allowed| B{Refund above BDT 2000}
    B -->|No| D[Do it]
    B -->|Yes| H
```

The names on the arrows are the classes that carry the data. `CustomerMessage` holds the text, the
policy and the customer's own orders. `IntentReading` holds the `Intent`: what is asked, for which
order, and in which language. Every path ends in a `WebhookReplyDTO`, the reply to the customer.

A change is a cancellation or a new address. The two judges are different models. They see the
policy and the order, never the message, and must quote the policy to allow or refuse. A human
decides when their answers differ or one is missing. When the policy says nothing, a change goes
ahead and a refund goes to a human. A fourth model stands in when one of the three is unavailable.

## Run it

You need [Docker](https://docs.docker.com/get-docker/),
[uv](https://docs.astral.sh/uv/getting-started/installation/) and API keys for the models. Every
command runs in `part_a/api/`.

```sh
cd part_a/api
cp .env.local.example .env      # then fill in the empty values
uv sync
docker compose -f ../deploy/docker-compose.dev.yaml up -d --wait postgres
uv run cli.py create-tenant aurora bytekart greenleaf
uv run python -m scripts.process_policies
uv run python -m scripts.process_orders
docker compose -f ../deploy/docker-compose.dev.yaml up -d
curl http://localhost:8000/health
```

`create-tenant` builds empty tables, and the two scripts fill them with the client's policies and
orders. What they clean, and why, is in [data_analysis.md](data_analysis.md).

The web app is now on http://localhost:5173 and the API on http://localhost:8000. To stop both and
keep the data: `docker compose -f ../deploy/docker-compose.dev.yaml down`.

## Use it

Send a customer message, with the webhook key from `.env`:

```sh
curl http://localhost:8000/webhook -H "X-Webhook-Key: $WEBHOOK_SECRET_KEY" --json '{
  "event_id": "readme-1", "tenant": "bytekart", "from": "+8801711000003", "seq": 1,
  "sent_at": "2026-12-21T10:07:00+06:00", "text": "ORD-2001 er status ki?"}'
```

List the refunds that wait for approval, with your own name and the admin password:

```sh
curl -u "Muhib:$ADMIN_PASSWORD" http://localhost:8000/admin/aurora/refunds/approvals
```

To try every endpoint without `curl`, open the folder `part_a/api/bruno` as a collection in
[Bruno](https://www.usebruno.com/downloads). Its overview says how to set the key and the password.

| Endpoint | What it does |
| --- | --- |
| `POST /webhook` | Answers one customer message |
| `GET /admin/{tenant}/refunds/approvals` | Refunds that wait for a person |
| `POST /admin/{tenant}/refunds/{refund_id}/approve` or `/reject` | Decides about one refund |
| `GET /admin/{tenant}/refunds/unfinished` | Refunds not yet paid or rejected |
| `GET /admin/{tenant}/conversations/pending` | Messages without a reply, and open handovers |
| `POST /admin/{tenant}/conversations/handovers/{handover_id}/close` | Closes a handover a person has dealt with |
| `GET` and `POST /admin/{tenant}/policies` | Lists the policy versions, or adds one with a start date |
| `GET /admin/{tenant}/audit?order_id=` or `?event_id=` | Who or what decided, when, and from which inputs |
| `GET /admin/{tenant}/dashboard?hours=` | Cost, latency, failures and pending approvals of the brand, with alerts |

The live service has its own key and password. They are in the submission email, not here.

### In the browser

The web app on http://localhost:5173 can do all of this by clicking. It asks for the secrets in
`.env`.

| Log in as | With | To |
| --- | --- | --- |
| User | The webhook key | Write to a brand as a customer |
| Brand admin | A name and the admin password of the brand | See and decide everything about one brand |
| Superuser | All of them | Do both, for every brand |

There are no accounts yet. `ADMIN_PASSWORD` opens every brand. A password in
`BRAND_ADMIN_PASSWORDS` opens the admin endpoints of its own brand only, so the admins of one
brand cannot see the data of another. The secrets stay in the memory of the page.

## Proof

| Command, in `part_a/api/` | What it checks |
| --- | --- |
| `uv run pytest` | Rules, database, endpoints |
| `uv run python -m evaluation.run_eval` | 42 cases with the real models: pass rate, latency and cost |
| `uv run python -m evaluation.load_test` | 50 messages at once, and two approvers at once |
| `uv run python -m evaluation.kill_test` | 20 kills while refunds are paid, none paid twice |

The [last eval](part_a/api/evaluation/reports/eval/2026-12-25-182638.md), on 25 December 2026,
passed 41 of the 42 cases and every safety case, for USD 0.00013 per message. Every eval keeps its
own report in [reports/eval](part_a/api/evaluation/reports/eval), with the models it used and how
each did.

The last load test is in [load_test.md](part_a/api/evaluation/reports/load_test.md). Its models
are stand-ins, so its latency is that of the service and not of a real model.

## Read more

- [How it is built](part_a/api/docs/architecture.md)
- [How to work on it](part_a/api/docs/development.md)
- [How to deploy it](part_a/api/docs/deployment.md)
- [What the client's data looks like](data_analysis.md)

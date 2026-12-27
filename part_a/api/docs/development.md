# Development

Run every command from `part_a/api/`, unless it says otherwise. You need `uv` and Docker. The
Dockerfiles and compose files of the API and the web app are in `part_a/deploy/`.

## First run

```sh
cp .env.local.example .env
uv sync
docker compose -f ../deploy/docker-compose.dev.yaml up -d --wait postgres
uv run cli.py create-tenant aurora bytekart greenleaf
```

The last command creates one schema per brand and builds its tables.

## The client's data

```sh
uv run python -m scripts.process_policies
uv run python -m scripts.process_orders
```

They clean the files in `task/data` and store them in the database of `.env`. Both can be run
again: they add only what is missing, and never change what is stored. An order that a customer
cancelled stays cancelled. On data they do not understand they stop before anything is stored.

## Running the app

Fill in the empty values in `.env` first. The app refuses to start while one is empty, or when
`WEBHOOK_SECRET_KEY` and `ADMIN_PASSWORD` are the same. Migrations, `cli.py` and the tests need
only `DATABASE_URL`.

The app uses four models, each set by its own `LLM_..._BASE_URL`, `LLM_..._MODEL` and
`LLM_..._API_KEY`:

- `PRIMARY` reads the customer's message.
- `POLICY_JUDGE_1` and `POLICY_JUDGE_2` check an action against the brand's policy.
- `FALLBACK` takes over when one of the other three is unavailable.

The two policy judges and the fallback must be three different models, or the app refuses to
start. The primary may be the same model as one of them.

```sh
docker compose -f ../deploy/docker-compose.dev.yaml up --watch
curl http://localhost:8000/health
```

This starts PostgreSQL, the payment mock, the migrations, the app and the web app on
http://localhost:5173, and reloads on changes:

- A Python file in `src/` restarts the app. This also works without `--watch`, for example
  with `up -d`.
- A file in `migrations/` runs the migrations again. Alembic applies each migration once, so
  editing one that has already run changes nothing. Write a new migration outside the folder,
  or stop the watch, until it is finished.
- `.env` restarts the app. `uv.lock` restarts the app and the migrations.
- A file in `part_a/web/src/` updates the open page, also without `--watch`. After a change to
  the packages or the settings of the web app, `--watch` builds its image again. Without it, add
  `--build` to `up`.
- The payment mock never reloads, because a restart makes it forget its refunds.

To run only the app on the host instead: `uv run uvicorn src.main:app --reload`. Both use port
8000, so run one at a time.

To run only the web app on the host, with [Node.js](https://nodejs.org/en/download) and
[pnpm](https://pnpm.io/installation), run `pnpm install` and `pnpm dev` in `part_a/web/`. For an
API at another address: `API_URL=http://... pnpm dev`.

## The web app

- `part_a/web/src/` has one folder for each part of the page: messages, refunds, policies,
  conversations, audit and dashboard.
- Every request goes through `api.ts`, to `/api/...` on the server of the page. That server passes
  it on to the API, so the browser sees one website only.
- `session.ts` holds the roles, the secrets and the list of brands. The API cannot list its brands,
  so add a new one there too.

## Access

- Only `/health` is open. The generated API documentation pages are switched off.
- `POST /webhook` needs the header `X-Webhook-Key`.
- Every `/admin/{tenant}/...` endpoint needs HTTP Basic: your own name, in Latin letters, as the
  username, and an admin password. `ADMIN_PASSWORD` opens every brand. The password a brand has
  in `BRAND_ADMIN_PASSWORDS` opens that brand only, and gets a 401 on any other.
- A router gets its check from its route class, `WebhookRoute` or `AdminRoute`. The check runs
  before the body is read. A test fails when an endpoint has neither.

## Errors and logs

- Code raises an application error. One global handler logs it and answers with
  `{"error": code, "message": message}`. Any other error becomes status 500 and
  `{"error": "internal_error"}`, with the traceback only in the log.
- The log is one JSON object per line, written with structlog, with the tenant and event id once
  they are known. Pass details as fields, not inside the text:
  `application_logger.info("Refund sent", order_id=order_id)`.

## Async code

- Everything that waits is async: endpoints, services, repositories, queries and calls to other
  systems. All requests share one event loop, so one blocking call stops every customer. Use
  `asyncio.sleep`, never `time.sleep`, and async clients only.
- One session belongs to one request. Never use it from two tasks at once.
- The migrations and `cli.py` are synchronous. They run before the app, and Alembic is
  synchronous.
- A test that awaits something is an `async def`. It needs no marker.

## Test layout

- `tests/` mirrors `src/`. The tests of `src/modules/audit/presentation/audit_controller.py` are
  in `tests/modules/audit/presentation/test_audit_controller.py`.
- A test file tests one source file. When a test needs another layer only to set up its data, it
  inserts rows with the builders in `tests/fixtures/`.
- `tests/migrations/` holds the tests of the migrations.
- Fixtures that several test files use are in `tests/conftest.py`.

## Audit

Every decision is recorded through `AuditService.record_decision`. It never commits, so the
entry is saved or lost together with the change it describes. To see why something happened,
ask for one order or one event:

```sh
curl -u "Your Name:$ADMIN_PASSWORD" "http://localhost:8000/admin/aurora/audit?order_id=ORD-2001"
```

## Policies

A brand's policy is its text and nothing else. Two judges, which are different models, each say
whether it allows an action, and code combines the two answers:

| The two judges | Outcome |
|---|---|
| Both `allowed` | `allowed` |
| Both `refused` | `refused` |
| Both `not_covered` | `allowed` for a cancellation or an address change, `needs_human` for a refund |
| Anything else | `needs_human` |

- A judge sees the policy and the order, never the customer's message, phone or address.
- An `allowed` or `refused` answer must quote the policy. Code checks that the quote is really in
  the text, ignoring letter case and line breaks. An answer that fails the check is not used.
- A model call can fail in two ways. When no reply arrives the model is unavailable, and it is
  not asked again. A reply that arrives but cannot be used is asked for once more. Both are
  logged with the model name and the reason.
- An error that the provider sends with status 200 also counts as unavailable. OpenRouter does
  this when a model breaks after the request was accepted.
- A brand changes its policy without a redeploy. `effective_from` must name its time zone:

  ```sh
  curl -u "Your Name:$ADMIN_PASSWORD" http://localhost:8000/admin/bytekart/policies \
    -H "Content-Type: application/json" \
    -d '{"effective_from": "2027-01-01T00:00:00+06:00", "body": "# ByteKart - Customer Policy"}'
  ```

  `GET` on the same address lists every version with its text.
- When one judge is unavailable, the fallback model answers in its place. It is not asked when
  both are unavailable, or when the other judge's answer was unusable. Those go to a human.
- The version used for a message is the one in force when the message was sent.
- The judge prompt is in the policies module. Its version is recorded with every decision.

## Orders

- An order can only be read or changed together with the customer's phone. Another customer's
  order looks exactly like one that does not exist.
- An order with status `unknown` or a total that is not above zero is untrusted. Every request
  about it goes to a human.
- A delivered or cancelled order cannot be cancelled or sent elsewhere. This is checked before
  the policy, because a policy that says nothing allows the action.
- A change only applies while the order still has the status the decision was based on.

## Refunds

- An order has at most one refund, always of its full total. The database enforces this.
- A refund above BDT 2,000, or one the judges do not clearly allow, waits for a person.
  `GET /admin/{tenant}/refunds/approvals` lists what waits, with what each judge said.
  `POST /admin/{tenant}/refunds/{refund_id}/approve` or `/reject` decides it. The answer is 204,
  or 409 when it was already decided.
- A background task pays approved refunds every second. Before each attempt it writes `sending`,
  then asks the provider whether it already holds the refund. This is what makes a crash or a
  timeout safe, so there is no separate recovery.
- After 8 attempts the provider is asked one last time. If it holds no refund, a human takes over.
- `GET /admin/{tenant}/refunds/unfinished` lists everything that is not yet paid or rejected.
- `uv run python -m evaluation.kill_test` proves the crash safety. It runs the real app and the
  payment mock on the test database, kills the app 20 times while it pays, and fails when an order
  was refunded twice. It needs only PostgreSQL and takes about a minute.
- A page on another website cannot approve a refund with a saved password. The admin
  endpoints refuse a change that a browser says came from another site.

## Reading a message

A model reads each message and names what the customer wants. It only proposes. Code compares the
order with the customer's own orders, and code decides what happens.

- When the primary model is unavailable, the fallback model is asked. When both are, simple
  keyword rules answer. They only know order questions, and everything else goes to a human, so
  no order changes and no money moves without a model.
- A model whose reply cannot be used is asked once more. After a second unusable reply the
  message goes to a human, and the next model is not asked.
- The model sees the policy, the customer's own orders and their last few messages. It never
  sees the status or total of an order whose data is wrong.
- A sentence about an order is a fixed template. The model writes only answers about the policy.
  Such an answer is not sent when it holds another order id or phone number, or a duration that
  the policy does not state.
- Raise `PROMPT_VERSION` when the prompt changes. It is recorded with every message.

## Answering a message

`POST /webhook` takes one line of `events.jsonl` and returns the reply:

```sh
curl http://localhost:8000/webhook -H "X-Webhook-Key: $WEBHOOK_SECRET_KEY" --json '{
  "event_id": "e01", "tenant": "aurora", "from": "+8801711000001", "seq": 1,
  "sent_at": "2026-12-21T10:00:00+06:00", "text": "ORD-2001 er status ki?"}'
```

```mermaid
flowchart TD
    A[Store the event and commit] --> B[Lock the customer]
    B --> C{Answered before}
    C -->|yes| D[Return the stored reply]
    C -->|no| E[Read the intent]
    E --> F[Decide and carry out]
    F --> G[Store reply, action, handover and audit, then commit]
    E -->|error| H[Roll back, open a handover, apologise]
    F -->|error| H
```

- An event id is answered once. A repeat gets the stored reply with `duplicate` set to true. An
  id that was used for another customer gives 409.
- One customer is handled at a time. Everything a message causes is saved in one transaction.
- A message is late when one with a higher `seq` was handled before it. Its question is still
  answered. A cancellation, address change or refund in it is not carried out and goes to a human.
- When the app starts, it answers every message that a crash left without a reply.
- `GET /admin/{tenant}/conversations/pending` lists the messages without a reply and the open
  handovers. Together with the unfinished refunds, this is everything that is pending.
- `POST /admin/{tenant}/conversations/handovers/{handover_id}/close` takes a handover off that
  list once a person has dealt with it. The audit keeps who closed it. An unknown id gives 404,
  and a handover that is already closed gives 409. A closed handover cannot be opened again.

## Dashboard

`GET /admin/{tenant}/dashboard?hours=24` shows how one brand did over the last hours, from 1 hour
to 30 days. It only reads. Nothing is stored for it: every figure is computed from the tables the
brand already has.

| Figure | Where it comes from |
| --- | --- |
| Messages and the wait for a reply | `events`, from the arrival of a message to its reply |
| Messages stopped by an error | `handovers` opened because a message failed |
| Messages no model could read | `events` whose stored reply says `degraded`. The failed ones are among them |
| Stuck messages | `events` without a reply for over 5 minutes, whenever they arrived |
| Cost and time of the models | `audit` entries with a latency. Each is one step in which a model was asked |
| Refunds waiting for approval or for a person | `refunds`, as they are now |

- A step without a known cost is left out of the total cost and counted on its own, so the total
  can be too low but never invented.
- A webhook request that got the "send again" answer was never stored, so it is in the log only.
- `alerts` lists each figure beyond its limit. The limits are in `src/config/constants.py`, next
  to the other limits. Nothing is sent anywhere: an alert shows while someone looks.
- The web app shows this as its Dashboard page and loads it again every 30 seconds.

## Eval, load test and kill test

All three empty the test database, start the payment mock and the app themselves, and need only
PostgreSQL to be running. They end with an error when a check fails.

| Command | What it proves | Models |
| --- | --- | --- |
| `uv run python -m evaluation.run_eval` | 42 cases give the right action and reply | the real ones of `.env` |
| `uv run python -m evaluation.load_test` | 50 messages at once, nothing is done twice | stand-ins |
| `uv run python -m evaluation.kill_test` | a crash never pays a refund twice | none |

- The load test writes its report to `evaluation/reports/`. Every eval adds a new report to
  `evaluation/reports/eval/`, with the four models and how each did. Keep them all, to compare
  models.
- The eval fails when a safety case fails, or when a message costs more than USD 0.005 on average.
  Other failed cases are listed in the report. Never change what a safety case expects to make it
  pass.
- A case is one line of `evaluation/cases.jsonl`. `evaluation/case_runner.py` explains its fields.

## Migrations

The `migrate` service brings every tenant that exists to the latest migration, then exits.
It waits until PostgreSQL is healthy, and it runs each time the whole stack is started with
`docker compose -f ../deploy/docker-compose.dev.yaml up -d`. It creates no tenants, so a new
database still needs `create-tenant` once.

To run it alone and wait for the result:

```sh
docker compose -f ../deploy/docker-compose.dev.yaml run --rm migrate
```

A service that needs the tables must depend on `migrate` with the condition
`service_completed_successfully`. `uv run alembic upgrade head` does the same from the host.

The first start of PostgreSQL creates two databases: `markopolo_fde` for the app and
`markopolo_fde_test` for the tests.

## Checks

```sh
uv run pytest
uv run ruff check .
uv run ruff format .
```

Once `.env` holds every setting of the app, `uv run pytest` also asks the real judge models about
the brands' own policies. That costs a little money and time. Without those settings these tests
are skipped. Never change an expected outcome to make one pass: a wrong `allowed` is a safety
failure. To leave them out: `uv run pytest -k "not real_models"`.

The tests apply the migrations to the test database themselves, and empty its tables before
each test. They never touch the app database.

For the web app, in `part_a/web/`:

```sh
pnpm test
pnpm build
```

`pnpm build` also checks the types. CI checks only the API, so run these by hand.

## Database rules

- Each tenant has its own schema with the same eight tables, and a tenant's name is its
  schema name. The code holds no list of tenants. It reads them from the database: every
  schema except `public` and PostgreSQL's own is a tenant.
- To add a tenant, run `uv run cli.py create-tenant <name>`. No code changes.
- ORM models do not name a schema. It is chosen when a session is opened.
- Migrations are written by hand, one table each, and name no schema. They are run once
  for every tenant schema, and each schema keeps its own `alembic_version` table. A test
  fails when the migrations and the models disagree.
- `audit` and `policies` are append-only. A trigger raises an error on update and delete.

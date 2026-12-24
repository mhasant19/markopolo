# Development

Run every command from `part_a/`. You need `uv` and Docker.

## First run

```sh
cp .env.local.example .env
uv sync
docker compose -f docker-compose.dev.yaml up -d --wait postgres
uv run cli.py create-tenant aurora bytekart greenleaf
```

The last command creates one schema per brand and builds its tables.

## Migrations

The `migrate` service brings every tenant that exists to the latest migration, then exits.
It waits until PostgreSQL is healthy, and it runs each time the whole stack is started with
`docker compose -f docker-compose.dev.yaml up -d`. It creates no tenants, so a new database
still needs `create-tenant` once.

To run it alone and wait for the result:

```sh
docker compose -f docker-compose.dev.yaml run --rm migrate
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

The tests apply the migrations to the test database themselves, and empty its tables before
each test. They never touch the app database.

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

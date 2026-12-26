"""Operator commands for this service. Run them from this folder.

uv run cli.py create-tenant <name> [<name> ...]
"""

from argparse import ArgumentParser, Namespace
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL

PROJECT_FOLDER = Path(__file__).parent


def create_tenants(tenant_names: list[str], database_url: URL | str | None = None) -> None:
    """Create a schema for each new tenant and build its tables.

    The work is done by the migration runner, which also checks the names. Asking for a
    tenant that already exists changes nothing. Every existing tenant is brought to the
    latest migration in the same run.

    `database_url` is for the tests. Left empty, the database in the app settings is used.
    """

    # The same as running `alembic -x tenant=<name> upgrade head`.
    migration_options = Namespace(x=[f"tenant={tenant_name}" for tenant_name in tenant_names])

    alembic_config = Config(PROJECT_FOLDER / "alembic.ini", cmd_opts=migration_options)
    alembic_config.attributes["database_url"] = database_url

    command.upgrade(alembic_config, "head")


def main() -> None:
    parser = ArgumentParser(description="Operator commands for the support agent service.")
    commands = parser.add_subparsers(dest="command", required=True)

    create_tenant_parser = commands.add_parser(
        "create-tenant",
        help="Create a new tenant: its database schema and all of its tables.",
    )
    create_tenant_parser.add_argument(
        "tenant_names",
        nargs="+",
        metavar="name",
        help="Lower-case letters, digits and underscores, starting with a letter.",
    )

    arguments = parser.parse_args()

    # There is only one command so far, and argparse has already made sure it was given.
    create_tenants(arguments.tenant_names)


if __name__ == "__main__":
    main()

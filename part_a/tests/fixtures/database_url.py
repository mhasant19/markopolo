"""Names the database that tests and evaluations may empty."""

from sqlalchemy import URL, make_url

from src.config.settings import DatabaseSettings


def read_test_database_url() -> URL:
    """Return the address of the test database, which sits beside the app database.

    It has the same name plus `_test`. Building the name here means that nothing that uses it
    can ever empty the app database.
    """

    app_database_url = make_url(DatabaseSettings().database_url)

    return app_database_url.set(database=f"{app_database_url.database}_test")

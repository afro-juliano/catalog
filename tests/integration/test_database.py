import os

from sqlalchemy import create_engine, text


def test_postgres_accepts_queries() -> None:
    database_url = os.environ["DATABASE_URL"]
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
            assert connection.execute(text("SELECT current_database()")).scalar_one() == "catalog"
            version = connection.execute(text("SHOW server_version")).scalar_one()
            assert version.startswith("17.12")
    finally:
        engine.dispose()

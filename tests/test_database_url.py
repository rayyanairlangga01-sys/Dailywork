from app.db import normalize_database_url


def test_normalize_postgres_urls_to_psycopg_driver():
    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgresql://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgresql+psycopg://u:p@host/db") == "postgresql+psycopg://u:p@host/db"


def test_leave_sqlite_urls_unchanged():
    assert normalize_database_url("sqlite:///./data/dailywork.db") == "sqlite:///./data/dailywork.db"

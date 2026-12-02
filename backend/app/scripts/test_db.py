from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test"
FORBIDDEN_DATABASE_NAMES = {"hospital_system", "postgres", "template0", "template1"}
SAFE_TEST_DATABASE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*_test$")


def _test_database_url(explicit_url: str | None) -> URL:
    raw_url = explicit_url or os.getenv("TEST_DATABASE_URL") or DEFAULT_TEST_DATABASE_URL
    url = make_url(raw_url)
    database_name = url.database

    if url.get_backend_name() != "postgresql":
        raise SystemExit("Refusing to use a non-PostgreSQL TEST_DATABASE_URL.")
    if not database_name:
        raise SystemExit("Refusing TEST_DATABASE_URL without an explicit database name.")
    if database_name in FORBIDDEN_DATABASE_NAMES:
        raise SystemExit(f"Refusing to use protected database name {database_name!r}.")
    if not SAFE_TEST_DATABASE_RE.fullmatch(database_name):
        raise SystemExit(
            "Refusing to use TEST_DATABASE_URL because the database name is not clearly test-only. "
            "Use a simple name ending in '_test', for example 'hospital_system_test'."
        )

    return url


def _maintenance_url(url: URL) -> URL:
    return url.set(database="postgres")


def _quoted_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def create_database_if_missing(url: URL) -> None:
    database_name = url.database
    if database_name is None:
        raise SystemExit("TEST_DATABASE_URL must include a database name.")

    engine = create_engine(_maintenance_url(url), isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            exists = connection.execute(
                text("select 1 from pg_database where datname = :database_name"),
                {"database_name": database_name},
            ).scalar()
            if exists:
                print(f"Test database already exists: {database_name}")
                return

            connection.execute(text(f"create database {_quoted_identifier(database_name)}"))
            print(f"Created test database: {database_name}")
    finally:
        engine.dispose()


def run_migrations(url: URL) -> None:
    os.environ["ALEMBIC_DATABASE_URL"] = url.render_as_string(hide_password=False)
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    command.upgrade(config, "head")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Safe local PostgreSQL test database helper.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    setup_parser = subparsers.add_parser("setup", help="Create the test database if it is missing.")
    setup_parser.add_argument(
        "--database-url",
        default=None,
        help="SQLAlchemy PostgreSQL URL. Defaults to TEST_DATABASE_URL or hospital_system_test.",
    )

    migrate_parser = subparsers.add_parser("migrate", help="Run Alembic migrations against the test database.")
    migrate_parser.add_argument(
        "--database-url",
        default=None,
        help="SQLAlchemy PostgreSQL URL. Defaults to TEST_DATABASE_URL or hospital_system_test.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    url = _test_database_url(args.database_url)

    if args.command == "setup":
        create_database_if_missing(url)
    elif args.command == "migrate":
        run_migrations(url)


if __name__ == "__main__":
    main()

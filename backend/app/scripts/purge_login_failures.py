"""Delete failed sign-in records older than LOGIN_FAILURE_RETENTION_DAYS.

Runs automatically (see app/services/login_failures.py); this entry point is
for cron or a manual purge, for example after lowering the retention period.
"""

from __future__ import annotations

import argparse
import logging
from typing import Sequence

import app.db.base  # noqa: F401 - register SQLAlchemy models before script execution.
from app.core.config import settings
from app.db.session import system_session
from app.services.login_failures import purge_expired_login_failures

logger = logging.getLogger(__name__)


def run_once() -> int:
    with system_session() as db:
        deleted = purge_expired_login_failures(db)
        db.commit()
    return deleted


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    deleted = run_once()
    logger.info(
        "login_failure_retention_purge deleted=%s retention_days=%s",
        deleted,
        settings.LOGIN_FAILURE_RETENTION_DAYS,
    )
    print(f"Deleted {deleted} failed sign-in record(s) older than {settings.LOGIN_FAILURE_RETENTION_DAYS} days.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

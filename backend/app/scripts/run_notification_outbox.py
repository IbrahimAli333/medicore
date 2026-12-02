from __future__ import annotations

import argparse
import logging
import time
from datetime import timedelta
from typing import Sequence

from app.db.session import system_session
from app.modules.notifications.outbox import NotificationOutboxWorker
from app.scripts.purge_login_failures import run_once as purge_login_failures


logger = logging.getLogger(__name__)


def run_once(*, limit: int, worker_id: str | None, lock_timeout_seconds: int) -> int:
    with system_session() as db:
        worker = NotificationOutboxWorker(
            db,
            worker_id=worker_id,
            lock_timeout=timedelta(seconds=lock_timeout_seconds),
        )
        return worker.process_due(limit=limit)


def purge_login_failures_if_due(last_purge: float | None, *, interval: float, now: float) -> float | None:
    """Run the failed sign-in retention purge at most once per ``interval`` seconds.

    This worker is the always-on process in production, so it also enforces
    retention when nobody fails to sign in for a while. A purge error is logged
    and retried next time; it never stops notification delivery.
    """
    if last_purge is not None and now - last_purge < interval:
        return last_purge
    try:
        deleted = purge_login_failures()
    except Exception:
        logger.exception("login_failure_retention_purge_failed")
        return last_purge
    logger.info("login_failure_retention_purge deleted=%s", deleted)
    return now


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Process due notification outbox deliveries.")
    parser.add_argument("--limit", type=int, default=50, help="Maximum outbox rows to claim per loop.")
    parser.add_argument("--interval", type=float, default=5.0, help="Seconds to sleep between loops.")
    parser.add_argument("--once", action="store_true", help="Process one batch and exit.")
    parser.add_argument("--max-loops", type=int, default=None, help="Optional loop limit for smoke tests.")
    parser.add_argument("--worker-id", default=None, help="Stable worker identifier for lock ownership.")
    parser.add_argument(
        "--lock-timeout-seconds",
        type=int,
        default=300,
        help="Processing locks older than this are released for retry.",
    )
    parser.add_argument(
        "--retention-interval",
        type=float,
        default=3600.0,
        help="Seconds between purges of failed sign-in records past LOGIN_FAILURE_RETENTION_DAYS.",
    )
    parser.add_argument("--log-level", default="INFO", help="Python logging level.")
    args = parser.parse_args(argv)

    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO), format="%(asctime)s %(levelname)s %(message)s")

    loops = 0
    last_purge: float | None = None
    while True:
        last_purge = purge_login_failures_if_due(last_purge, interval=args.retention_interval, now=time.monotonic())
        processed = run_once(
            limit=args.limit,
            worker_id=args.worker_id,
            lock_timeout_seconds=args.lock_timeout_seconds,
        )
        logger.info("notification_outbox_batch processed=%s limit=%s", processed, args.limit)
        loops += 1
        if args.once or (args.max_loops is not None and loops >= args.max_loops):
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())

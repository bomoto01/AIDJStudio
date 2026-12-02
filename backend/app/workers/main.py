"""Standalone Cloud Audio Worker Process: `python -m app.workers.main`."""

from __future__ import annotations

import os
import signal
import time
import uuid

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.logging import logger
from app.workers.queue import claim_next_job, process_claimed_job, recover_stale_jobs, update_heartbeat

_SHUTDOWN = False


def _handle_signal(signum, frame):
    global _SHUTDOWN
    _SHUTDOWN = True
    logger.log("info", "worker.shutdown_requested", signal=signum)


def run_worker_loop(poll_interval: float = 2.0, max_iterations: int | None = None) -> None:
    settings = get_settings()
    worker_id = os.getenv("WORKER_ID") or f"worker-{uuid.uuid4().hex[:8]}"

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    logger.log("info", "worker.started", worker_id=worker_id, env=settings.app_env)
    with SessionLocal() as db:
        recover_stale_jobs(db)
        update_heartbeat(db, worker_id, "idle", None)

    iterations = 0
    while not _SHUTDOWN:
        if max_iterations is not None and iterations >= max_iterations:
            break
        iterations += 1

        with SessionLocal() as db:
            job = claim_next_job(db, worker_id)
            if job:
                update_heartbeat(db, worker_id, "busy", job.id)
                process_claimed_job(db, job, worker_id, settings)
                update_heartbeat(db, worker_id, "idle", None)
            else:
                update_heartbeat(db, worker_id, "idle", None)

        if not _SHUTDOWN and (max_iterations is None or iterations < max_iterations):
            time.sleep(poll_interval)

    with SessionLocal() as db:
        update_heartbeat(db, worker_id, "stopped", None)
    logger.log("info", "worker.stopped", worker_id=worker_id)


if __name__ == "__main__":
    interval = float(os.getenv("WORKER_POLL_INTERVAL", "2.0"))
    run_worker_loop(poll_interval=interval)

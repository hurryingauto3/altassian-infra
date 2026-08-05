"""Worker entry point: BLPOP loop, graceful shutdown, dispatches to handlers."""
from __future__ import annotations

import logging
import signal
import sys

import redis

from app import config
from app.db import Database
from app.queue import Queue

from . import handlers

logger = logging.getLogger("broker.worker")


class _Shutdown:
    flag = False


def _install_signal_handlers() -> None:
    def _stop(signum, _frame):
        logger.info("received signal %s; finishing current task then exiting", signum)
        _Shutdown.flag = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)


def run() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
    )
    settings = config.load()
    db = Database(settings.db_path)
    queue = Queue(settings.queue_url, settings.queue_key)

    _install_signal_handlers()
    logger.info(
        "worker ready (queue=%s key=%s, poll=%ss, latency=%sms)",
        settings.queue_url, settings.queue_key,
        settings.worker_poll_timeout, settings.worker_simulate_latency_ms,
    )

    try:
        while not _Shutdown.flag:
            try:
                message = queue.dequeue(timeout=settings.worker_poll_timeout)
            except redis.RedisError as e:
                logger.error("redis error during BLPOP: %s; backing off", e)
                _backoff()
                continue
            if message is None:
                continue
            try:
                handlers.handle(
                    db=db,
                    message=message,
                    simulate_latency_ms=settings.worker_simulate_latency_ms,
                )
            except Exception:
                logger.exception("unhandled error processing message; continuing")
    finally:
        queue.close()
        db.close()
        logger.info("worker stopped")
    return 0


def _backoff() -> None:
    import time
    time.sleep(1.0)


if __name__ == "__main__":
    sys.exit(run())

"""Worker service entry point."""

import logging
import sys
from pathlib import Path

# Add server to path (main.py is at server/adapter/inbound/worker/main.py)
sys.path.insert(0, str(Path(__file__).parents[3]))

from adapter.inbound.worker.processor import run_worker_loop
from adapter.outbound.mongodb.connection import DATABASE_NAME, get_mongodb_client
from bootstrap.worker import bootstrap_worker
from utils.logging import setup_structured_logging

# Set up structured JSON logging
setup_structured_logging()

logger = logging.getLogger(__name__)


def main():
    """Main entry point for worker service."""
    logger.info("Starting OPAD Worker service...")
    logger.info("This service consumes jobs from Redis queue and executes CrewAI")

    try:
        client = get_mongodb_client()
        if client is None:
            logger.error("Cannot start worker: MongoDB connection failed")
            sys.exit(1)
        worker = bootstrap_worker(client[DATABASE_NAME])
        if not worker.job_queue.ping():
            logger.error("Cannot start worker: Redis connection failed")
            sys.exit(1)

        run_worker_loop(worker.repo, worker.job_queue, worker.generation)
    except KeyboardInterrupt:
        logger.info("Worker stopped")
    except Exception:
        logger.exception("Fatal error")
        sys.exit(1)


if __name__ == "__main__":
    main()

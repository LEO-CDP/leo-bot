import asyncio

import structlog

from leobot_apps.main_config import setup_logging
from leocdp.profile_worker import ProfileJobWorker


logger = structlog.get_logger(__name__)


async def start_worker(worker_instance):
    """Start a worker and report failures with its worker name."""
    name = worker_instance.__class__.__name__
    logger.info("worker.starting", worker=name)

    try:
        await worker_instance.run()
    except Exception as ex:
        logger.error("worker.crashed", worker=name, error=str(ex))


async def main():
    setup_logging()
    logger.info("system.booting", message="Worker system initializing")

    workers = [
        ProfileJobWorker(),
    ]
    tasks = [asyncio.create_task(start_worker(worker)) for worker in workers]

    logger.info(
        "system.running",
        workers=[worker.__class__.__name__ for worker in workers],
    )
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())

"""
jobs.py – The regular work that no request starts.

    python -m app.jobs

Run exactly one of these beside the web server. Inside the web server, each of its
processes would repeat the work, and Zoho charges for every question.
"""

import asyncio
from datetime import timedelta

import structlog

import app.main  # noqa: F401 – sets up logging as the web server does
from app.services.account_deletion import erase_overdue
from app.services.membership_jobs import (
    end_overdue_memberships,
    repeat,
    warn_of_ending_memberships,
)
from app.stores import connect, disconnect, repair

log = structlog.get_logger(__name__)

JOBS = [
    (end_overdue_memberships, timedelta(hours=1)),
    (warn_of_ending_memberships, timedelta(days=1)),
    (erase_overdue, timedelta(days=1)),
    # Daily, as it reads every member.
    (repair, timedelta(days=1)),
]


async def main() -> None:
    try:
        await connect()
        log.info("jobs_started", jobs=[job.__name__ for job, _ in JOBS])
        await asyncio.gather(*(repeat(job, every) for job, every in JOBS))
    finally:
        await disconnect()


if __name__ == "__main__":
    asyncio.run(main())

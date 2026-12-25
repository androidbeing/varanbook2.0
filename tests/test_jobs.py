"""test_jobs.py – The process that does the regular work."""

import asyncio

import pytest

from app import jobs


async def test_every_job_runs_until_the_process_is_stopped(monkeypatch):
    calls = []
    done = asyncio.Event()

    def _note(name):
        async def _call():
            calls.append(name)

        return _call

    async def _repeat(job, every):
        calls.append(job.__name__)
        if len(calls) == 1 + len(jobs.JOBS):
            done.set()
        await asyncio.sleep(3600)

    monkeypatch.setattr(jobs, "connect", _note("connect"))
    monkeypatch.setattr(jobs, "disconnect", _note("disconnect"))
    monkeypatch.setattr(jobs, "repeat", _repeat)
    process = asyncio.create_task(jobs.main())
    await asyncio.wait_for(done.wait(), 5)
    process.cancel()
    with pytest.raises(asyncio.CancelledError):
        await process
    assert calls[0] == "connect" and calls[-1] == "disconnect"
    assert set(calls[1:-1]) == {
        "end_overdue_memberships",
        "warn_of_ending_memberships",
        "erase_overdue",
        "repair",
    }

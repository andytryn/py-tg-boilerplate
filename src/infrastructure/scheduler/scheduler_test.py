import asyncio

import pytest

from src.infrastructure.scheduler.scheduler import AbortSignal, ScheduledJob, Scheduler


class QuietLogger:
    def error(self, message: str, details: object = None) -> None:
        pass

    def info(self, message: str, details: object = None) -> None:
        pass


async def wait_for(predicate: object, timeout: float = 1.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate() and asyncio.get_running_loop().time() < deadline:  # type: ignore[operator]
        await asyncio.sleep(0.005)
    assert predicate()  # type: ignore[operator]


async def test_runs_jobs_at_intervals_without_overlapping() -> None:
    scheduler = Scheduler(QuietLogger())
    active_runs = 0
    maximum_active_runs = 0
    run_count = 0

    async def run(signal: AbortSignal) -> None:
        nonlocal active_runs, maximum_active_runs, run_count
        active_runs += 1
        maximum_active_runs = max(maximum_active_runs, active_runs)
        run_count += 1
        await asyncio.sleep(0.012)
        active_runs -= 1

    scheduler.register(ScheduledJob("sample watcher", 5, run))
    scheduler.start()
    await wait_for(lambda: run_count >= 2)
    await scheduler.stop()

    assert run_count >= 2
    assert active_runs == 0
    assert maximum_active_runs == 1


async def test_allows_registering_after_start_and_stops_future_executions() -> None:
    scheduler = Scheduler(QuietLogger())
    run_count = 0
    scheduler.start()

    def run(signal: AbortSignal) -> None:
        nonlocal run_count
        run_count += 1

    scheduler.register(ScheduledJob("late job", 5, run))
    await asyncio.sleep(0.015)
    await scheduler.stop()
    stopped_run_count = run_count
    await asyncio.sleep(0.015)

    assert stopped_run_count > 0
    assert run_count == stopped_run_count


def test_rejects_invalid_and_duplicate_registrations() -> None:
    scheduler = Scheduler(QuietLogger())
    job = ScheduledJob("unique", 10, lambda signal: None)
    scheduler.register(job)
    with pytest.raises(ValueError, match="already registered"):
        scheduler.register(job)
    with pytest.raises(ValueError, match="Invalid interval"):
        scheduler.register(ScheduledJob("unique", 0, lambda signal: None))
    with pytest.raises(ValueError, match="must have a name"):
        scheduler.register(ScheduledJob("  ", 10, lambda signal: None))


async def test_aborts_active_jobs_on_shutdown() -> None:
    scheduler = Scheduler(QuietLogger())
    received_signal: list[AbortSignal] = []

    def run(signal: AbortSignal) -> None:
        received_signal.append(signal)

    scheduler.register(ScheduledJob("abortable job", 1, run))
    scheduler.start()
    await asyncio.sleep(0.005)
    await scheduler.stop()

    assert received_signal
    assert all(signal.aborted for signal in received_signal)


async def test_continues_scheduling_after_failure() -> None:
    error_count = 0

    class CountingLogger:
        def error(self, message: str, details: object = None) -> None:
            nonlocal error_count
            error_count += 1

        def info(self, message: str, details: object = None) -> None:
            pass

    scheduler = Scheduler(CountingLogger())
    run_count = 0

    def run(signal: AbortSignal) -> None:
        nonlocal run_count
        run_count += 1
        if run_count == 1:
            raise RuntimeError("expected test failure")

    scheduler.register(ScheduledJob("recovering job", 2, run))
    scheduler.start()
    await wait_for(lambda: run_count >= 2)
    await scheduler.stop()

    assert run_count >= 2
    assert error_count == 1


async def test_does_not_allow_restarting_after_shutdown() -> None:
    scheduler = Scheduler(QuietLogger())
    await scheduler.stop()
    with pytest.raises(RuntimeError, match="has stopped"):
        scheduler.start()

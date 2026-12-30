import asyncio
import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from src.infrastructure.logging.logger import logger as default_logger

MAX_TIMEOUT_MS = 2_147_483_647


class SchedulerLogger(Protocol):
    def error(self, message: str, details: Any = None) -> None: ...

    def info(self, message: str, details: Any = None) -> None: ...


class AbortSignal:
    def __init__(self) -> None:
        self._aborted = False

    @property
    def aborted(self) -> bool:
        return self._aborted

    def _abort(self) -> None:
        self._aborted = True


JobRun = Callable[[AbortSignal], None | Awaitable[None]]


@dataclass
class ScheduledJob:
    name: str
    interval_ms: int
    run: JobRun


@dataclass
class RegisteredJob:
    name: str
    interval_ms: int
    run: JobRun
    task: asyncio.Task[None] | None = None


class Scheduler:
    def __init__(self, logger: SchedulerLogger | None = None) -> None:
        self.logger = logger if logger is not None else default_logger
        self.jobs: dict[str, RegisteredJob] = {}
        self.abort_signal = AbortSignal()
        self.abort_event = asyncio.Event()
        self.started = False
        self.stopped = False
        self.stop_future: asyncio.Future[None] | None = None

    def register(self, job: ScheduledJob | RegisteredJob) -> None:
        if self.stopped:
            raise RuntimeError("Cannot register a job after the scheduler has stopped.")
        if not job.name.strip():
            raise ValueError("Scheduled jobs must have a name.")
        if not isinstance(job.interval_ms, int) or not (1 <= job.interval_ms <= MAX_TIMEOUT_MS):
            raise ValueError(f'Invalid interval for scheduled job "{job.name}".')
        if job.name in self.jobs:
            raise ValueError(f'Scheduled job "{job.name}" is already registered.')

        registered = RegisteredJob(job.name, job.interval_ms, job.run)
        self.jobs[job.name] = registered
        if self.started:
            self.schedule(registered)

    def start(self) -> None:
        if self.stopped:
            raise RuntimeError("Cannot start a scheduler that has stopped.")
        if self.started:
            return

        self.started = True
        for job in self.jobs.values():
            self.schedule(job)
        if self.jobs:
            self.logger.info(f"Scheduler started with {len(self.jobs)} job(s).")

    async def stop(self) -> None:
        if self.stop_future is not None:
            await self.stop_future
            return

        self.started = False
        self.stopped = True
        self.abort_signal._abort()
        self.abort_event.set()
        tasks = [job.task for job in self.jobs.values() if job.task is not None]

        async def _finish() -> None:
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            if self.jobs:
                self.logger.info("Scheduler stopped.")

        self.stop_future = asyncio.ensure_future(_finish())
        await self.stop_future

    def schedule(self, job: RegisteredJob) -> None:
        if not self.started or self.stopped or job.task is not None:
            return
        job.task = asyncio.create_task(self.run_job(job))

    async def run_job(self, job: RegisteredJob) -> None:
        try:
            while True:
                try:
                    await asyncio.wait_for(self.abort_event.wait(), timeout=job.interval_ms / 1000)
                    return
                except TimeoutError:
                    pass
                if not self.started or self.stopped:
                    return
                try:
                    result = job.run(self.abort_signal)
                    if inspect.isawaitable(result):
                        await result
                except Exception:
                    self.logger.error(f'Scheduled job "{job.name}" failed.')
                if not self.started or self.stopped:
                    return
        finally:
            if job.task is asyncio.current_task():
                job.task = None

"""
Background Worker Dispatcher for long-running DB-Lens operations:
- Schema + Data Comparisons
- SQL Dump Generation
- DDL/DML Migration Execution
"""
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict

from app.jobs.store import JobStateStore, job_store

logger = logging.getLogger("dblens.jobs.queue")


class AsyncJobDispatcher:
    """Submits heavy operations to a bounded worker pool and tracks progress in JobStateStore."""

    def __init__(self, store: JobStateStore = job_store, max_workers: int = 4) -> None:
        self._store = store
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="dblens-worker")

    def enqueue(
        self,
        job_type: str,
        user_id: int,
        label: str,
        task_fn: Callable[[Callable[[int, str], None]], Dict[str, Any]],
    ) -> Dict[str, Any]:
        job_id = str(uuid.uuid4())
        initial_state = self._store.create_job(job_id=job_id, job_type=job_type, user_id=user_id, label=label)
        self._executor.submit(self._execute, job_id, task_fn)
        return initial_state

    def _execute(
        self,
        job_id: str,
        task_fn: Callable[[Callable[[int, str], None]], Dict[str, Any]],
    ) -> None:
        def report_progress(percent: int, step: str) -> None:
            self._store.update_progress(
                job_id,
                status="RUNNING",
                progress=percent,
                step=step,
                log_message=f"{percent}% - {step}",
            )

        try:
            report_progress(10, "Worker acquired job; initializing execution")
            result = task_fn(report_progress)
            self._store.update_progress(
                job_id,
                status="COMPLETED",
                progress=100,
                step="Completed successfully",
                log_message="100% - Job completed successfully",
                result=result,
            )
        except Exception as exc:
            logger.exception("Background job %s failed", job_id)
            self._store.update_progress(
                job_id,
                status="FAILED",
                step="Failed",
                log_message=f"ERROR: {exc}",
                error=str(exc),
            )


job_dispatcher = AsyncJobDispatcher()

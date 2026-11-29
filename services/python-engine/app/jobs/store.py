"""
Distributed-ready Job State & Progress Store.
Uses Redis when REDIS_URL is reachable so multiple backend workers share live job state,
with an automatic thread-safe in-memory fallback for local dev / offline tests.
"""
import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.redis_client import get_redis_client

logger = logging.getLogger("dblens.jobs.store")

JOB_TTL_SECONDS = 86400  # 24 hours
JOB_KEY_PREFIX = "dblens:job:"
JOB_INDEX_KEY = "dblens:jobs:index"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStateStore:
    """Stores and retrieves live async job progress (PENDING, RUNNING, COMPLETED, FAILED)."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self._redis_client = get_redis_client(redis_url)
        self._lock = threading.RLock()
        self._memory_store: Dict[str, Dict[str, Any]] = {}

    def create_job(self, job_id: str, job_type: str, user_id: int, label: str) -> Dict[str, Any]:
        now = _utc_now()
        record: Dict[str, Any] = {
            "job_id": job_id,
            "job_type": job_type,
            "user_id": user_id,
            "label": label,
            "status": "PENDING",
            "progress": 0,
            "step": "Queued for background execution",
            "logs": [f"[{now}] Job queued ({job_type})"],
            "result": None,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        self._save(job_id, record)
        return record

    def update_progress(
        self,
        job_id: str,
        *,
        status: Optional[str] = None,
        progress: Optional[int] = None,
        step: Optional[str] = None,
        log_message: Optional[str] = None,
        result: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        with self._lock:
            record = self.get_job(job_id)
            if not record:
                return None

            now = _utc_now()
            if status is not None:
                record["status"] = status
            if progress is not None:
                record["progress"] = max(0, min(100, int(progress)))
            if step is not None:
                record["step"] = step
            if log_message:
                record.setdefault("logs", []).append(f"[{now}] {log_message}")
            if result is not None:
                record["result"] = result
            if error is not None:
                record["error"] = error
            record["updated_at"] = now

            self._save(job_id, record)
            return record

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        if self._redis_client is not None:
            try:
                raw = self._redis_client.get(f"{JOB_KEY_PREFIX}{job_id}")
                if raw:
                    return json.loads(raw)
            except Exception as exc:
                logger.debug("Redis get_job failed, falling back to memory: %s", exc)

        with self._lock:
            item = self._memory_store.get(job_id)
            return json.loads(json.dumps(item)) if item else None

    def list_jobs(self, limit: int = 25) -> List[Dict[str, Any]]:
        if self._redis_client is not None:
            try:
                job_ids = self._redis_client.lrange(JOB_INDEX_KEY, 0, limit - 1)
                results: List[Dict[str, Any]] = []
                for jid in job_ids:
                    job = self.get_job(jid)
                    if job:
                        results.append(job)
                if results:
                    return results
            except Exception as exc:
                logger.debug("Redis list_jobs failed, falling back to memory: %s", exc)

        with self._lock:
            items = list(self._memory_store.values())
            items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return items[:limit]

    def _save(self, job_id: str, record: Dict[str, Any]) -> None:
        with self._lock:
            self._memory_store[job_id] = record

        if self._redis_client is not None:
            try:
                self._redis_client.setex(
                    f"{JOB_KEY_PREFIX}{job_id}",
                    JOB_TTL_SECONDS,
                    json.dumps(record),
                )
                self._redis_client.lpush(JOB_INDEX_KEY, job_id)
                self._redis_client.ltrim(JOB_INDEX_KEY, 0, 99)
            except Exception as exc:
                logger.debug("Redis save failed, keeping in-memory copy: %s", exc)


job_store = JobStateStore()

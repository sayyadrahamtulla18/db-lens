"""Connection preflight routes for testing single and dual database reachability."""
import asyncio
from typing import Dict

from fastapi import APIRouter, HTTPException

from app.adapters.factory import get_adapter
from app.models import ConnectionTestResult, DatabaseConfig, DualConnectionTestResult

router = APIRouter(prefix="/api/projects", tags=["Connections & Preflight"])


@router.post("/test-connection", response_model=ConnectionTestResult)
def test_connection(cfg: DatabaseConfig):
    adapter = get_adapter(cfg.model_dump(by_alias=True))
    return adapter.test_connection()


@router.post("/test-dual-connection", response_model=DualConnectionTestResult)
async def test_dual_connection(payload: Dict[str, DatabaseConfig]):
    src_cfg = payload.get("source")
    tgt_cfg = payload.get("target")

    if not src_cfg or not tgt_cfg:
        raise HTTPException(status_code=400, detail="Both source and target configs required")

    loop = asyncio.get_running_loop()
    src_adapter = get_adapter(src_cfg.model_dump(by_alias=True), is_source=True)
    tgt_adapter = get_adapter(tgt_cfg.model_dump(by_alias=True), is_source=False)

    src_task = loop.run_in_executor(None, src_adapter.test_connection)
    tgt_task = loop.run_in_executor(None, tgt_adapter.test_connection)

    src_res, tgt_res = await asyncio.gather(src_task, tgt_task)
    both_ok = src_res.get("success", False) and tgt_res.get("success", False)
    return {
        "source": src_res,
        "target": tgt_res,
        "both_connected": both_ok,
    }

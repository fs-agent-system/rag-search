from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import require_api_key
from ..redis_client import RagRedis, get_redis
from ..schemas import IndexWorkspaceRequest

router = APIRouter(prefix="/v1/index", tags=["index"], dependencies=[Depends(require_api_key)])


@router.post("/workspace")
def index_workspace(request: IndexWorkspaceRequest) -> dict:
    redis = get_redis()
    job_id = f"idx_{uuid4().hex}"
    if not redis.acquire_index_lock(request.project_id, job_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Indexing already running for project_id")
    job = {"job_id": job_id, **request.model_dump(), "force_recreate": False}
    redis.set_json(RagRedis.index_job_key(job_id), {"status": "queued", "project_id": request.project_id, "force_recreate": False}, 24 * 60 * 60)
    redis.enqueue_index_job(job)
    return {"job_id": job_id, "status": "queued", "project_id": request.project_id, "workspace_id": request.workspace_id, "force_recreate": False}

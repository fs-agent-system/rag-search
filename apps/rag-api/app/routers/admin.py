from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from ..auth import require_admin_token, require_api_key
from ..config import settings
from ..redis_client import RagRedis, get_redis
from ..role_policy import load_role_policy
from ..schemas import IndexWorkspaceRequest

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_api_key)])
admin_router = APIRouter(dependencies=[Depends(require_admin_token)])
VECTOR_SIZE = 384


@router.get("/ready")
def ready() -> dict:
    policy = load_role_policy()
    return {"status": "ready", "roles": sorted(policy.get("roles", {}).keys())}


@admin_router.post("/reset-index")
def reset_index() -> dict:
    client = QdrantClient(url=settings.qdrant_url, timeout=settings.request_timeout_seconds)
    try:
        client.delete_collection(collection_name=settings.qdrant_collection)
    except Exception:
        # Qdrant returns an error if the collection does not exist; the desired state is still empty.
        pass
    client.create_collection(
        collection_name=settings.qdrant_collection,
        vectors_config=qm.VectorParams(size=VECTOR_SIZE, distance=qm.Distance.COSINE),
    )
    return {"status": "reset", "collection": settings.qdrant_collection}


@admin_router.post("/reindex-workspace")
def reindex_workspace(request: IndexWorkspaceRequest) -> dict:
    redis = get_redis()
    job_id = f"idx_{uuid4().hex}"
    if not redis.acquire_index_lock(request.project_id, job_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Indexing already running for project_id")
    job = {"job_id": job_id, **request.model_dump(), "force_recreate": True}
    redis.set_json(RagRedis.index_job_key(job_id), {"status": "queued", "project_id": request.project_id, "admin": True, "force_recreate": True}, 24 * 60 * 60)
    redis.enqueue_index_job(job)
    return {"job_id": job_id, "status": "queued", "project_id": request.project_id, "workspace_id": request.workspace_id, "force_recreate": True}


router.include_router(admin_router)

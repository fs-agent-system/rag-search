from fastapi import APIRouter, Depends

from ..auth import require_api_key
from ..schemas import IndexWorkspaceRequest

router = APIRouter(prefix="/v1/index", tags=["index"], dependencies=[Depends(require_api_key)])


@router.post("/workspace")
def index_workspace(request: IndexWorkspaceRequest) -> dict:
    return {"job_id": "idx_mvp", "status": "queued", "project_id": request.project_id, "workspace_id": request.workspace_id}

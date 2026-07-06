from fastapi import APIRouter, Depends

from ..auth import require_api_key
from ..schemas import TranslateRequest
from ..translator import translate_vi_to_en

router = APIRouter(prefix="/v1/translate", tags=["translate"], dependencies=[Depends(require_api_key)])


@router.post("/vi-to-en")
def translate(request: TranslateRequest) -> dict:
    return translate_vi_to_en(request.text, preserve_terms=request.preserve_terms)

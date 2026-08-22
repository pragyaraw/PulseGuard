from fastapi import APIRouter, Query

from app.config import get_settings
from app.schemas.api import DetectionRunResponseOut
from app.workers.tasks import run_detection_task

router = APIRouter(prefix="/api/detection", tags=["detection"])
settings = get_settings()


@router.post("/run", response_model=DetectionRunResponseOut)
def run_detection(merchant_id: str = Query(default=settings.default_merchant_id)):
    result = run_detection_task.delay(merchant_id).get(timeout=120)
    return result

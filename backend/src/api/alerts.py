from fastapi import APIRouter, Depends
from typing import AsyncIterator

from src.core.db import get_session
from src.schemas import AlertItem
from src.services.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["alerts"])


async def get_alert_service() -> AsyncIterator[AlertService]:
    async with get_session() as session:
        yield AlertService(session)


@router.get("", response_model=list[AlertItem])
async def list_alerts_view(service: AlertService = Depends(get_alert_service)):
    return await service.list_alerts()

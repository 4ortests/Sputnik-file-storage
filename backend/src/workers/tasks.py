import asyncio
from pathlib import Path

from celery import Celery, chain

from src.core.config import settings
from src.core.db import get_session
from src.models import StoredFile
from src.services import storage
from src.services.alert_service import AlertService

celery_app = Celery("file_tasks", broker=settings.redis_url, backend=settings.redis_url)

_worker_loop: asyncio.AbstractEventLoop | None = None


def run_in_worker_loop(coroutine):
    global _worker_loop
    if _worker_loop is None or _worker_loop.is_closed():
        _worker_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_worker_loop)
    return _worker_loop.run_until_complete(coroutine)


async def _scan_file_for_threats(file_id: str) -> str:
    async with get_session() as session:
        file_item = await session.get(StoredFile, file_id)
        if not file_item:
            return file_id

        file_item.processing_status = "processing"
        reasons: list[str] = []
        extension = Path(file_item.original_name).suffix.lower()

        if extension in settings.suspicious_extensions:
            reasons.append(f"suspicious extension {extension}")
        if file_item.size > settings.max_upload_size:
            reasons.append("file is larger than 10 MB")
        if extension == ".pdf" and file_item.mime_type not in {"application/pdf", "application/octet-stream"}:
            reasons.append("pdf extension does not match mime type")

        file_item.scan_status = "suspicious" if reasons else "clean"
        file_item.scan_details = ", ".join(reasons) if reasons else "no threats found"
        file_item.requires_attention = bool(reasons)
        await session.commit()

    return file_id


async def _extract_file_metadata(file_id: str) -> str:
    async with get_session() as session:
        file_item = await session.get(StoredFile, file_id)
        if not file_item:
            return file_id

        stored_path = storage.stored_path_for(file_item.stored_name)
        if not stored_path.exists():
            file_item.processing_status = "failed"
            file_item.scan_status = file_item.scan_status or "failed"
            file_item.scan_details = "stored file not found during metadata extraction"
            await session.commit()
            return file_id

        metadata = {
            "extension": Path(file_item.original_name).suffix.lower(),
            "size_bytes": file_item.size,
            "mime_type": file_item.mime_type,
        }

        if file_item.mime_type.startswith("text/"):
            line_count, char_count = storage.count_text_lines_and_chars(stored_path)
            metadata["line_count"] = line_count
            metadata["char_count"] = char_count
        elif file_item.mime_type == "application/pdf":
            metadata["approx_page_count"] = storage.scan_pdf_page_marker_count(stored_path)

        file_item.metadata_json = metadata
        file_item.processing_status = "processed"
        await session.commit()

    return file_id


async def _send_file_alert(file_id: str) -> None:
    async with get_session() as session:
        file_item = await session.get(StoredFile, file_id)
        if not file_item:
            return

        alert_service = AlertService(session)
        if file_item.processing_status == "failed":
            await alert_service.create_alert(file_id, "critical", "File processing failed")
        elif file_item.requires_attention:
            await alert_service.create_alert(
                file_id, "warning", f"File requires attention: {file_item.scan_details}"
            )
        else:
            await alert_service.create_alert(file_id, "info", "File processed successfully")


@celery_app.task(name="scan_file_for_threats")
def scan_file_for_threats(file_id: str) -> str:
    return run_in_worker_loop(_scan_file_for_threats(file_id))


@celery_app.task(name="extract_file_metadata")
def extract_file_metadata(file_id: str) -> str:
    return run_in_worker_loop(_extract_file_metadata(file_id))


@celery_app.task(name="send_file_alert")
def send_file_alert(file_id: str) -> None:
    run_in_worker_loop(_send_file_alert(file_id))


def dispatch_file_pipeline(file_id: str) -> None:
    chain(
        scan_file_for_threats.s(file_id),
        extract_file_metadata.s(),
        send_file_alert.s(),
    ).apply_async()

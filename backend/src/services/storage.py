import asyncio
from pathlib import Path

from fastapi import UploadFile

from src.core.config import settings

CHUNK_SIZE = 1024 * 1024  # 1 MB


def build_stored_name(file_id: str, original_filename: str | None) -> str:
    suffix = Path(original_filename or "").suffix
    return f"{file_id}{suffix}"


async def save_upload_streamed(upload_file: UploadFile, stored_name: str) -> int:
    stored_path = settings.storage_dir / stored_name
    size = 0

    def _write_chunk(f, chunk: bytes) -> None:
        f.write(chunk)

    with stored_path.open("wb") as f:
        while chunk := await upload_file.read(CHUNK_SIZE):
            await asyncio.to_thread(_write_chunk, f, chunk)
            size += len(chunk)

    return size


def stored_path_for(stored_name: str) -> Path:
    return settings.storage_dir / stored_name


def delete_stored_file(stored_name: str) -> None:
    path = stored_path_for(stored_name)
    if path.exists():
        path.unlink()


def scan_pdf_page_marker_count(path: Path) -> int:
    marker = b"/Type /Page"
    overlap = len(marker) - 1
    count = 0
    tail = b""

    with path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            buffer = tail + chunk
            count += buffer.count(marker)
            tail = buffer[-overlap:] if overlap else b""

    return max(count, 1)


def count_text_lines_and_chars(path: Path) -> tuple[int, int]:
    line_count = 0
    char_count = 0
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line_count += 1
            char_count += len(line)
    return line_count, char_count

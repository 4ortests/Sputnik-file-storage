import mimetypes
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import StoredFile
from src.repositories.alert_repository import AlertRepository
from src.repositories.file_repository import FileRepository
from src.services import storage
from src.workers.tasks import dispatch_file_pipeline


class FileService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = FileRepository(session)
        self._alert_repo = AlertRepository(session)

    async def list_files(self) -> list[StoredFile]:
        return await self._repo.list_all()

    async def get_file(self, file_id: str) -> StoredFile:
        file_item = await self._repo.get(file_id)
        if not file_item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        return file_item

    async def create_file(self, title: str, upload_file: UploadFile) -> StoredFile:
        file_id = str(uuid4())
        stored_name = storage.build_stored_name(file_id, upload_file.filename)
        size = await storage.save_upload_streamed(upload_file, stored_name)

        if size == 0:
            storage.delete_stored_file(stored_name)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File is empty")

        file_item = StoredFile(
            id=file_id,
            title=title,
            original_name=upload_file.filename or stored_name,
            stored_name=stored_name,
            mime_type=upload_file.content_type
            or mimetypes.guess_type(stored_name)[0]
            or "application/octet-stream",
            size=size,
            processing_status="uploaded",
        )
        file_item = await self._repo.add(file_item)
        dispatch_file_pipeline(file_item.id)
        return file_item

    async def update_file(self, file_id: str, title: str) -> StoredFile:
        file_item = await self.get_file(file_id)
        file_item.title = title
        return await self._repo.save(file_item)

    async def delete_file(self, file_id: str) -> None:
        file_item = await self.get_file(file_id)
        await self._alert_repo.delete_for_file(file_id)
        storage.delete_stored_file(file_item.stored_name)
        await self._repo.delete(file_item)

    async def get_file_path(self, file_id: str):
        file_item = await self.get_file(file_id)
        stored_path = storage.stored_path_for(file_item.stored_name)
        if not stored_path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found")
        return file_item, stored_path

import os
from pathlib import Path


class Settings:
    def __init__(self) -> None:
        self.postgres_user = os.environ.get("POSTGRES_USER", "")
        self.postgres_password = os.environ.get("POSTGRES_PASSWORD", "")
        self.postgres_host = os.environ.get("POSTGRES_HOST", "")
        self.postgres_port = os.environ.get("PGPORT", "5432")
        self.postgres_db = os.environ.get("POSTGRES_DB", "")
        self.redis_url = os.environ.get("REDIS_URL", "redis://backend-redis:6379/0")

        base_dir = Path(__file__).resolve().parent.parent.parent
        self.storage_dir = base_dir / "storage" / "files"
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        self.max_upload_size = 10 * 1024 * 1024  # 10 MB, вынесено из tasks.py в конфиг
        self.suspicious_extensions = {".exe", ".bat", ".cmd", ".sh", ".js"}

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()

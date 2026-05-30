import uuid
from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class FilePassword(SQLModel, table=True):
    __tablename__ = "file_passwords"

    raw_file_id: uuid.UUID = Field(primary_key=True, foreign_key="raw_files.id")
    encrypted_password: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

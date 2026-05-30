import uuid
from datetime import datetime, timezone
from sqlmodel import Field, SQLModel


class RawFile(SQLModel, table=True):
    __tablename__ = "raw_files"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    original_filename: str
    file_hash: str = Field(unique=True, index=True)
    file_type: str | None = None
    mime_type: str | None = None
    local_path: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    detected_source: str | None = None
    detected_account_type: str | None = None
    status: str = "uploaded"
    error_message: str | None = None


class RawFileRead(SQLModel):
    id: uuid.UUID
    original_filename: str
    file_hash: str
    file_type: str | None
    mime_type: str | None
    local_path: str
    uploaded_at: datetime
    detected_source: str | None
    detected_account_type: str | None
    status: str
    error_message: str | None

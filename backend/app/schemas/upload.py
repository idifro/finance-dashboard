import uuid
from pydantic import BaseModel


class UploadResult(BaseModel):
    id: uuid.UUID
    original_filename: str
    file_hash: str
    file_type: str | None
    status: str
    duplicate: bool
    message: str

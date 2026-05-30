import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlmodel import Session, select

from app.core.config import settings
from app.models.raw_file import RawFile


def compute_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def detect_file_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return "pdf"
    if ext in (".xls", ".xlsx"):
        return "excel"
    if ext == ".csv":
        return "csv"
    return "unknown"


async def store_upload(
    content: bytes,
    filename: str,
    mime_type: str | None,
    session: Session,
) -> tuple[RawFile, bool]:
    """
    Store an uploaded file and create a DB record.
    Returns (RawFile, is_duplicate).
    """
    file_hash = compute_hash(content)

    # Duplicate check
    existing = session.exec(
        select(RawFile).where(RawFile.file_hash == file_hash)
    ).first()
    if existing:
        return existing, True

    # Persist file
    raw_dir = settings.raw_files_dir
    raw_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(filename).suffix
    local_path = raw_dir / f"{uuid.uuid4().hex}{ext}"
    local_path.write_bytes(content)

    raw_file = RawFile(
        original_filename=filename,
        file_hash=file_hash,
        file_type=detect_file_type(filename),
        mime_type=mime_type,
        local_path=str(local_path),
        uploaded_at=datetime.now(timezone.utc),
        status="uploaded",
    )
    session.add(raw_file)
    session.commit()
    session.refresh(raw_file)
    return raw_file, False

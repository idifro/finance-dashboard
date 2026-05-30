"""
Password storage service.

Passwords are encrypted at rest with Fernet symmetric encryption.
The key is derived from SECRET_KEY in settings.
Passwords are never returned via API — only used internally during parsing.
"""

import base64
import hashlib
import uuid
from datetime import datetime, timezone

from cryptography.fernet import Fernet
from sqlmodel import Session

from app.core.config import settings
from app.models.file_password import FilePassword


def _fernet() -> Fernet:
    key = hashlib.sha256(settings.secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def set_password(raw_file_id: uuid.UUID, plaintext: str, session: Session) -> None:
    encrypted = _fernet().encrypt(plaintext.encode()).decode()
    existing = session.get(FilePassword, raw_file_id)
    if existing:
        existing.encrypted_password = encrypted
        existing.updated_at = datetime.now(timezone.utc)
        session.add(existing)
    else:
        session.add(FilePassword(raw_file_id=raw_file_id, encrypted_password=encrypted))
    session.commit()


def get_password(raw_file_id: uuid.UUID, session: Session) -> str | None:
    record = session.get(FilePassword, raw_file_id)
    if not record:
        return None
    return _fernet().decrypt(record.encrypted_password.encode()).decode()


def delete_password(raw_file_id: uuid.UUID, session: Session) -> None:
    record = session.get(FilePassword, raw_file_id)
    if record:
        session.delete(record)
        session.commit()


def has_password(raw_file_id: uuid.UUID, session: Session) -> bool:
    return session.get(FilePassword, raw_file_id) is not None

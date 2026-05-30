"""
PDF unlock service using pikepdf.

Tries the stored password for a file and returns a decrypted copy in a temp path.
"""


class NeedsPasswordError(Exception):
    """Raised when a PDF is password-protected but no password is stored."""

import shutil
import tempfile
import uuid
from pathlib import Path

import pikepdf
from sqlmodel import Session

from app.services.passwords import get_password


def unlock_pdf(local_path: str, raw_file_id: uuid.UUID, session: Session) -> str:
    """
    Return a path to an unlocked (decrypted) copy of the PDF.

    - If the PDF is not encrypted, returns the original path as-is.
    - If encrypted and a password is stored, decrypts to a temp file and returns that path.
    - If encrypted but no password is stored (or password is wrong), raises ValueError.

    Caller is responsible for cleaning up the temp file if it differs from local_path.
    """
    try:
        # Try opening without a password first
        with pikepdf.open(local_path):
            pass
        return local_path  # not encrypted
    except pikepdf.PasswordError:
        pass  # encrypted — need password

    password = get_password(raw_file_id, session)
    if not password:
        raise NeedsPasswordError(
            f"PDF {Path(local_path).name} is password-protected but no password is stored. "
            "Please set the password via the Upload page."
        )

    try:
        tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        tmp.close()
        with pikepdf.open(local_path, password=password) as pdf:
            pdf.save(tmp.name)
        return tmp.name
    except pikepdf.PasswordError:
        raise ValueError(
            f"Stored password for {Path(local_path).name} is incorrect. "
            "Please update it via the Upload page."
        )

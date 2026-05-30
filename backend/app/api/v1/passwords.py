import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app.db.session import get_session
from app.models.raw_file import RawFile
from app.services.auth import get_current_user
from app.services.passwords import delete_password, has_password, set_password

router = APIRouter(
    prefix="/uploads",
    tags=["passwords"],
    dependencies=[Depends(get_current_user)],
)


class PasswordIn(BaseModel):
    password: str


class PasswordStatus(BaseModel):
    raw_file_id: uuid.UUID
    has_password: bool


@router.post("/{file_id}/password", response_model=PasswordStatus)
def set_file_password(
    file_id: uuid.UUID,
    body: PasswordIn,
    session: Session = Depends(get_session),
) -> PasswordStatus:
    if not session.get(RawFile, file_id):
        raise HTTPException(status_code=404, detail="File not found")
    set_password(file_id, body.password, session)
    return PasswordStatus(raw_file_id=file_id, has_password=True)


@router.delete("/{file_id}/password", response_model=PasswordStatus)
def remove_file_password(
    file_id: uuid.UUID,
    session: Session = Depends(get_session),
) -> PasswordStatus:
    if not session.get(RawFile, file_id):
        raise HTTPException(status_code=404, detail="File not found")
    delete_password(file_id, session)
    return PasswordStatus(raw_file_id=file_id, has_password=False)


@router.get("/{file_id}/password/status", response_model=PasswordStatus)
def get_password_status(
    file_id: uuid.UUID,
    session: Session = Depends(get_session),
) -> PasswordStatus:
    if not session.get(RawFile, file_id):
        raise HTTPException(status_code=404, detail="File not found")
    return PasswordStatus(raw_file_id=file_id, has_password=has_password(file_id, session))

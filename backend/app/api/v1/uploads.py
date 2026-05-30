from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlmodel import Session, select

from app.db.session import get_session
from app.models.raw_file import RawFile, RawFileRead
from app.schemas.upload import UploadResult
from app.services.auth import get_current_user
from app.services.upload import store_upload

router = APIRouter(
    prefix="/uploads",
    tags=["uploads"],
    dependencies=[Depends(get_current_user)],
)


@router.post("/", response_model=list[UploadResult])
async def upload_files(
    request: Request,
    files: list[UploadFile] = File(...),
    session: Session = Depends(get_session),
) -> list[UploadResult]:
    results = []
    for file in files:
        content = await file.read()
        raw_file, is_duplicate = await store_upload(
            content=content,
            filename=file.filename or "unknown",
            mime_type=file.content_type,
            session=session,
        )

        # Enqueue parse task for new (non-duplicate) uploads
        if not is_duplicate:
            await request.app.state.arq.enqueue_job(
                "process_file", str(raw_file.id)
            )

        results.append(
            UploadResult(
                id=raw_file.id,
                original_filename=raw_file.original_filename,
                file_hash=raw_file.file_hash,
                file_type=raw_file.file_type,
                status=raw_file.status,
                duplicate=is_duplicate,
                message=(
                    "Duplicate — file already uploaded previously"
                    if is_duplicate
                    else "Uploaded — parsing queued"
                ),
            )
        )
    return results


@router.get("/", response_model=list[RawFileRead])
def list_uploads(session: Session = Depends(get_session)) -> list[RawFile]:
    return list(session.exec(select(RawFile).order_by(RawFile.uploaded_at.desc())).all())


@router.post("/{file_id}/retry", response_model=RawFileRead)
async def retry_parse(
    file_id: str,
    request: Request,
    session: Session = Depends(get_session),
) -> RawFile:
    """Re-enqueue parsing for a file — useful after setting a password or when parsing failed."""
    import uuid as _uuid
    try:
        fid = _uuid.UUID(file_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid file ID")

    raw_file = session.get(RawFile, fid)
    if not raw_file:
        raise HTTPException(status_code=404, detail="File not found")

    raw_file.status = "uploaded"
    raw_file.error_message = None
    session.add(raw_file)
    session.commit()
    session.refresh(raw_file)

    await request.app.state.arq.enqueue_job("process_file", str(fid))
    return raw_file

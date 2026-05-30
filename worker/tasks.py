"""
ARQ worker tasks.

Run with:
    uv run arq worker.tasks.WorkerSettings
"""

import os
import uuid

from arq.connections import RedisSettings


async def process_file(ctx: dict, raw_file_id: str) -> dict:
    """Parse and stage a raw uploaded file."""
    from sqlmodel import Session

    from app.db.session import engine
    from app.services.ingestion import process_file as _process

    with Session(engine) as session:
        result = _process(uuid.UUID(raw_file_id), session)
    return result


class WorkerSettings:
    functions = [process_file]
    redis_settings = RedisSettings.from_dsn(
        os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    )

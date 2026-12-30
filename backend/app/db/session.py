"""Create database sessions lazily to keep the liveness route independent."""

from collections.abc import Iterator
from functools import lru_cache

from fastapi import Depends, HTTPException
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.auth.dependencies import get_settings
from app.config import Settings

settings_dependency = Depends(get_settings)


@lru_cache(maxsize=4)
def engine_for(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def get_db(settings: Settings = settings_dependency) -> Iterator[Session]:
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Database not configured")
    with Session(engine_for(settings.database_url)) as session:
        yield session

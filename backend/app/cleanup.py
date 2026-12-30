"""Run retention independently of app startup, e.g. from an external scheduler.

External deletion adapters are intentionally unavailable until those providers are
implemented. Pending markers remain durable and cause a nonzero exit status.
"""

import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import DeletionTask
from app.db.session import engine_for
from app.retention import ExternalDeletionError, expire_records, retry_external_deletions


class UnavailableAdapters:
    def delete_object(self, key: str) -> None:
        raise ExternalDeletionError("Object storage deletion is not configured")

    def delete_vectors(self, owner_id: str, document_id: str) -> None:
        raise ExternalDeletionError("Vector deletion is not configured")


def main() -> int:
    settings = Settings()
    if not settings.database_url:
        print("DATABASE_URL is required", file=sys.stderr)
        return 1
    with Session(engine_for(settings.database_url)) as db:
        expired = expire_records(db)
        completed = retry_external_deletions(db, UnavailableAdapters())
        pending = db.scalar(select(func.count()).select_from(DeletionTask))
    print(f"expired={expired} completed={completed} pending={pending}")
    return 1 if pending else 0


if __name__ == "__main__":
    raise SystemExit(main())

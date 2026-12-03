from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import AdminElevations
from app.database.database import ensure_exists
from app.users.model import User


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def become_admin(self, user_id: UUID, expiry: datetime) -> None:
        if not ensure_exists(user_id, self.db, User).can_become_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not allowed to elevate to admin",
            )
        AdminElevations(self.db).start(user_id, expiry)

from fastapi import APIRouter

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.schema_request import BecomeAdmin
from app.authorization.admin.schema_response import AdminElevationResponse
from app.authorization.admin.service import AdminService
from app.core.auth.auth import AuthenticatedUser
from app.database.deps import DbSession

router = APIRouter(prefix="/v2/authz/admin", tags=["Authorization"])


@router.get("")
def get_admin_elevation(
    db: DbSession,
    user: AuthenticatedUser,
) -> AdminElevationResponse:
    return AdminElevations(db).current(user.id)


@router.post("")
def become_admin(
    request: BecomeAdmin,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    AdminService(db).become_admin(user.id, request.expiry)


@router.delete("")
def revoke_admin(
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    AdminElevations(db).revoke(user.id)

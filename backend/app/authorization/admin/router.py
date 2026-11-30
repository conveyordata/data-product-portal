from fastapi import APIRouter

from app.authorization.admin.schema_request import BecomeAdmin
from app.authorization.admin.service import AdminService
from app.core.auth.auth import AuthenticatedUser
from app.database.deps import DbSession

router = APIRouter(
    prefix="/v2/authz/role_assignments/global",
    tags=["Authorization - Role assignments"],
)


@router.post("/become_admin")
def become_admin(
    request: BecomeAdmin,
    db: DbSession,
    user: AuthenticatedUser,
):
    AdminService(db).become_admin(user.id, request.expiry)


@router.post("/revoke_admin")
def revoke_admin(
    db: DbSession,
    user: AuthenticatedUser,
):
    AdminService(db).revoke(user.id)

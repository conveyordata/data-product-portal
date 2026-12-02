from fastapi import APIRouter, Depends

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.schema_request import BecomeAdmin
from app.authorization.admin.schema_response import AdminElevationResponse
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.database.deps import DbSession

router = APIRouter(prefix="/v2/authz/admin", tags=["Authorization"])


@router.get("")
def get_admin_elevation(
    db: DbSession,
    user: AuthenticatedUser,
) -> AdminElevationResponse:
    return AdminElevations(db).current(user.id)


@router.post(
    "",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__BECOME_ADMIN, EmptyResolver))
    ],
)
def become_admin(
    request: BecomeAdmin,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    AdminElevations(db).start(user.id, request.expiry)


@router.delete("")
def revoke_admin(
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    AdminElevations(db).revoke(user.id)

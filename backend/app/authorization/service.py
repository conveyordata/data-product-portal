from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.authorization.admin.status import AdminStatus
from app.authorization.schema_response import AdminElevationResponse, ElevationStatus
from app.core.authz import Authorization
from app.core.authz.actions import AuthorizationAction
from app.core.authz.resolvers import output_port_parent


class AuthorizationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def check_access(
        self,
        *,
        user_id: UUID,
        action: AuthorizationAction,
        resource: Optional[UUID],
        domain: Optional[UUID],
    ) -> bool:
        dom = "*" if domain is None else str(domain)
        obj = "*" if resource is None else str(resource)
        parent = output_port_parent(self.db, obj) if action.targets_output_port else "*"
        return Authorization(self.db).has_access(
            sub=str(user_id),
            dom=dom,
            obj=obj,
            parent=parent,
            act=action,
        )

    def admin_elevation(self, user_id: UUID) -> AdminElevationResponse:
        elevation = AdminStatus(self.db).current(user_id)
        if elevation is None:
            return AdminElevationResponse(elevation=ElevationStatus.NONE)
        if elevation.expiry is None:
            return AdminElevationResponse(elevation=ElevationStatus.PERMANENT)
        return AdminElevationResponse(
            elevation=ElevationStatus.TEMPORARY, expiry=elevation.expiry
        )

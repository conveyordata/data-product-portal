from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.authz import Authorization
from app.core.authz.actions import AuthorizationAction
from app.core.authz.resolvers import resolver_for


class AuthorizationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def check_access(
        self,
        *,
        user_id: UUID,
        action: AuthorizationAction,
        resource: Optional[UUID],
    ) -> bool:
        context = resolver_for(action).context(self.db, resource)
        return Authorization(self.db).has_access(
            sub=str(user_id),
            dom=context.domain_id,
            obj=context.object_id,
            parent=context.parent_id,
            act=action,
        )

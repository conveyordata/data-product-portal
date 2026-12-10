import factory

from app.authorization.role_assignments.domain.model import DomainRoleAssignment
from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from tests.factories import RoleFactory
from tests.factories.model_factory import AuthorizationSyncedFactory


class DomainRoleAssignmentFactory(
    AuthorizationSyncedFactory, factory.alchemy.SQLAlchemyModelFactory
):
    class Meta:
        model = DomainRoleAssignment

    id = factory.Faker("uuid4")
    domain_id = factory.Faker("uuid4")
    identity_id = factory.Faker("uuid4")
    role_id = factory.SubFactory(RoleFactory)


def grant_domain_action(identity_id, domain_id, action: AuthorizationAction):
    return DomainRoleAssignmentFactory(
        identity_id=identity_id,
        domain_id=domain_id,
        role_id=RoleFactory(scope=Scope.DOMAIN, permissions=[action]).id,
    )

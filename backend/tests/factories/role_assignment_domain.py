import factory

from app.authorization.role_assignments.domain.model import DomainRoleAssignment
from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from tests.factories import RoleFactory
from tests.factories.model_factory import AuthorizationSyncedFactory, ModelFactory


class DomainRoleAssignmentFactory(
    AuthorizationSyncedFactory, ModelFactory[DomainRoleAssignment]
):
    class Meta:
        model = DomainRoleAssignment

    class Params:
        permissions: list[AuthorizationAction] | None = None

    id = factory.Faker("uuid4")
    domain_id = factory.Faker("uuid4")
    identity_id = factory.Faker("uuid4")
    role_id = factory.Maybe(
        "permissions",
        yes_declaration=factory.LazyAttribute(
            lambda o: RoleFactory(scope=Scope.DOMAIN, permissions=o.permissions).id
        ),
        no_declaration=factory.SubFactory(RoleFactory),
    )

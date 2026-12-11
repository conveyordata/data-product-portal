import factory

from app.authorization.role_assignments.domain.model import DomainRoleAssignment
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

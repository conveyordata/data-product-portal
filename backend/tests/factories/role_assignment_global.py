import factory

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.identities.model import Identity
from tests.factories.model_factory import AuthorizationSyncedFactory, Invalidates


class GlobalRoleAssignmentFactory(
    AuthorizationSyncedFactory, factory.alchemy.SQLAlchemyModelFactory
):
    class Meta:
        model = GlobalRoleAssignment

    _invalidates = Invalidates(Identity, GlobalRoleAssignment.identity_id)

    id = factory.Faker("uuid4")
    identity_id = factory.Faker("uuid4")
    role_id = factory.Faker("uuid4")
    decision = DecisionStatus.APPROVED

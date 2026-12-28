import factory

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from tests.factories.model_factory import AuthorizationSyncedFactory, ModelFactory


class GlobalRoleAssignmentFactory(
    AuthorizationSyncedFactory, ModelFactory[GlobalRoleAssignment]
):
    class Meta:
        model = GlobalRoleAssignment

    id = factory.Faker("uuid4")
    identity_id = factory.Faker("uuid4")
    role_id = factory.Faker("uuid4")
    decision = DecisionStatus.APPROVED

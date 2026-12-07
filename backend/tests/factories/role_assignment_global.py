import factory

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.identities.model import Identity
from tests.factories.model_factory import AuthorizationSyncedFactory


class GlobalRoleAssignmentFactory(
    AuthorizationSyncedFactory, factory.alchemy.SQLAlchemyModelFactory
):
    class Meta:
        model = GlobalRoleAssignment

    @staticmethod
    def _touches(assignment):
        return Identity, assignment.identity_id

    id = factory.Faker("uuid4")
    identity_id = factory.Faker("uuid4")
    role_id = factory.Faker("uuid4")
    decision = DecisionStatus.APPROVED

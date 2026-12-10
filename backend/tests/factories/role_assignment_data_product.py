import factory

from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from tests.factories import RoleFactory
from tests.factories.model_factory import AuthorizationSyncedFactory


class DataProductRoleAssignmentFactory(
    AuthorizationSyncedFactory, factory.alchemy.SQLAlchemyModelFactory
):
    class Meta:
        model = DataProductRoleAssignment

    id = factory.Faker("uuid4")
    data_product_id = factory.Faker("uuid4")
    identity_id = factory.Faker("uuid4")
    role_id = factory.SubFactory(RoleFactory)
    decision = DecisionStatus.APPROVED

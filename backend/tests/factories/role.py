from typing import Final

import factory
from faker import Faker
from sqlalchemy import select

from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype
from app.core.authz.actions import AuthorizationAction
from tests import test_session
from tests.factories.model_factory import (
    AuthorizationSyncedFactory,
    ModelFactory,
)

faker: Final[Faker] = Faker()


class RoleFactory(AuthorizationSyncedFactory, ModelFactory[Role]):
    class Meta:
        model = Role

    id = factory.Faker("uuid4")
    name = factory.Sequence(lambda _: faker.unique.name())
    scope = factory.Faker("random_element", elements=("global", "dataset"))
    description = factory.Faker("text")
    permissions = factory.Faker(
        "random_elements",
        elements=[
            int(action)
            for action in AuthorizationAction
            if action is not AuthorizationAction.GLOBAL__BECOME_ADMIN
        ],
        unique=True,
    )

    @classmethod
    def data_product_owner(cls) -> Role:
        return test_session.scalar(
            select(Role)
            .where(Role.prototype == Prototype.OWNER)
            .where(Role.scope == "data_product")
        )

    @classmethod
    def domain_owner(cls) -> Role:
        return test_session.scalar(
            select(Role)
            .where(Role.prototype == Prototype.OWNER)
            .where(Role.scope == "domain")
        )

    @classmethod
    def dataset_owner(cls) -> Role:
        return test_session.scalar(
            select(Role)
            .where(Role.prototype == Prototype.OWNER)
            .where(Role.scope == "dataset")
        )

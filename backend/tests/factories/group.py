import factory
from faker import Faker

from app.groups.model import Group, GroupMembership

from .identity import IdentityFactory
from .model_factory import CasbinSyncedFactory
from .user import UserFactory

fake = Faker()


class GroupFactory(IdentityFactory[Group]):
    class Meta:
        model = Group

    display_name = factory.Sequence(lambda n: f"Group {n}")


class GroupMembershipFactory(
    CasbinSyncedFactory, factory.alchemy.SQLAlchemyModelFactory
):
    class Meta:
        model = GroupMembership

    group = factory.SubFactory(GroupFactory)
    member = factory.SubFactory(UserFactory)

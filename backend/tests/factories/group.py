import factory
from faker import Faker

from app.groups.model import Group, GroupMembership
from tests.factories.model_factory import ModelFactory

from .identity import IdentityFactory
from .model_factory import AuthorizationSyncedFactory
from .user import UserFactory

fake = Faker()


class GroupFactory(IdentityFactory[Group]):
    class Meta:
        model = Group

    display_name = factory.Sequence(lambda n: f"Group {n}")


class GroupMembershipFactory(AuthorizationSyncedFactory, ModelFactory[GroupMembership]):
    class Meta:
        model = GroupMembership

    group = factory.SubFactory(GroupFactory)
    member = factory.SubFactory(UserFactory)

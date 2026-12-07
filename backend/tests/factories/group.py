import factory
from faker import Faker

from app.groups.model import Group, GroupMembership
from app.identities.model import Identity

from .identity import IdentityFactory
from .model_factory import AuthorizationSyncedFactory, Invalidates
from .user import UserFactory

fake = Faker()


class GroupFactory(IdentityFactory[Group]):
    class Meta:
        model = Group

    display_name = factory.Sequence(lambda n: f"Group {n}")


class GroupMembershipFactory(
    AuthorizationSyncedFactory, factory.alchemy.SQLAlchemyModelFactory
):
    class Meta:
        model = GroupMembership

    _invalidates = Invalidates(Identity, GroupMembership.member_identity_id)

    group = factory.SubFactory(GroupFactory)
    member = factory.SubFactory(UserFactory)

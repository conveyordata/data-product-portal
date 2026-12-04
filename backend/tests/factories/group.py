import factory
from faker import Faker

from app.groups.model import Group, GroupMembership
from tests import test_session
from tests.session_util import casbin_sync_now

from .identity import IdentityFactory
from .user import UserFactory

fake = Faker()


class GroupFactory(IdentityFactory[Group]):
    class Meta:
        model = Group

    display_name = factory.Sequence(lambda n: f"Group {n}")


class GroupMembershipFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = GroupMembership

    group = factory.SubFactory(GroupFactory)
    member = factory.SubFactory(UserFactory)

    @factory.post_generation
    def sync_membership(self, create, extracted, **kwargs):
        if create:
            casbin_sync_now(test_session).membership(
                self.group_id, [self.member_identity_id]
            )

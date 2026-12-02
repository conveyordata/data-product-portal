import factory
from faker import Faker

from app.core.authz.authorization import CasbinPolicies
from app.groups.model import Group, GroupMembership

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
            CasbinPolicies().assign_group_memberships(
                memberships=[(self.member_identity_id, self.group_id)]
            )

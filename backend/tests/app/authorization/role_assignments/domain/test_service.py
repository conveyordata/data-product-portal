import pytest

from app.authorization.role_assignments.domain.service import (
    DomainRoleAssignmentService,
)
from app.authorization.roles.schema import Scope
from app.configuration.domains.model import Domain as DomainModel
from tests.factories import (
    DomainFactory,
    DomainRoleAssignmentFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import row_lock_modes


@pytest.mark.parametrize(
    "call",
    [
        lambda service, id: service.delete_assignment(id),
        lambda service, id: service.update_assignment(
            id, RoleFactory(scope=Scope.DOMAIN).id
        ),
    ],
    ids=["delete_assignment", "update_assignment"],
)
def test_owner_change__locks_the_domain(session, call):
    domain = DomainFactory()
    owner_role = RoleFactory.domain_owner()
    owner, _ = (
        DomainRoleAssignmentFactory(
            domain_id=domain.id, identity_id=UserFactory().id, role_id=owner_role.id
        )
        for _ in range(2)
    )

    call(DomainRoleAssignmentService(session), owner.id)

    assert "For Update" in row_lock_modes(session, DomainModel.__table__, domain.id)

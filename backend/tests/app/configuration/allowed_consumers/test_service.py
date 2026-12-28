import pytest
from fastapi import HTTPException

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.configuration.allowed_consumers.service import AllowedConsumersService
from tests.factories import (
    GroupFactory,
    InputPortFactory,
    OutputPortFactory,
    UserFactory,
)
from tests.session_util import recorded_selects


class TestAllowedConsumersService:
    def test_ensure_no_consumers_cut_off__query_count_is_constant(self, session):
        output_port = OutputPortFactory()

        def add_grants(n: int) -> None:
            for _ in range(n):
                for identity in (UserFactory(), GroupFactory()):
                    InputPortFactory(
                        output_port=output_port,
                        consuming_abstract_data_product=None,
                        consuming_identity=identity,
                        status=InputPortStatus.APPROVED,
                    )

        def count_queries() -> int:
            session.expire_all()
            allowed = {output_port.id: AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS}
            with recorded_selects() as queries, pytest.raises(HTTPException):
                AllowedConsumersService(session).ensure_no_consumers_cut_off(allowed)
            return len(queries)

        add_grants(1)
        count_queries()
        baseline = count_queries()
        add_grants(4)

        assert count_queries() == baseline

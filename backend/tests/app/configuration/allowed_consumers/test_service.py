import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.configuration.allowed_consumers.service import (
    ALLOWED_CONSUMERS_LOCK,
    AllowedConsumersService,
)
from app.data_products.technical_assets.service import TechnicalAssetService
from tests import engine
from tests.factories import (
    GroupFactory,
    InputPortFactory,
    OutputPortFactory,
    TechnicalAssetFactory,
    UserFactory,
)
from tests.session_util import recorded_selects


class TestAllowedConsumersService:
    @pytest.mark.parametrize(
        "ensure",
        [
            AllowedConsumersService.ensure_allows_data_products,
            AllowedConsumersService.ensure_allows_identities,
        ],
    )
    def test_ensure_allows__waits_while_allowed_consumers_change(self, session, ensure):
        output_port = OutputPortFactory()
        session.execute(select(func.set_config("lock_timeout", "100ms", True)))
        with engine.connect() as admin, admin.begin():
            admin.execute(
                select(
                    func.pg_advisory_xact_lock(func.hashtext(ALLOWED_CONSUMERS_LOCK))
                )
            )
            with pytest.raises(OperationalError, match="lock timeout"):
                ensure(AllowedConsumersService(session), output_port.id)
        session.rollback()

    def test_update_allowed_consumers__waits_while_a_consumer_is_added(self, session):
        session.execute(select(func.set_config("lock_timeout", "100ms", True)))
        with engine.connect() as owner, owner.begin():
            owner.execute(
                select(
                    func.pg_advisory_xact_lock_shared(
                        func.hashtext(ALLOWED_CONSUMERS_LOCK)
                    )
                )
            )
            with pytest.raises(OperationalError, match="lock timeout"):
                AllowedConsumersService(session).update_allowed_consumers(
                    "FakeTechnicalAssetConfiguration", AllowedConsumers.IDENTITIES
                )
        session.rollback()

    def test_link_output_port_to_technical_asset__waits_while_a_consumer_is_added(
        self, session
    ):
        output_port = OutputPortFactory()
        technical_asset = TechnicalAssetFactory(owner=output_port.data_product)
        actor = UserFactory()
        session.execute(select(func.set_config("lock_timeout", "100ms", True)))
        with engine.connect() as owner, owner.begin():
            owner.execute(
                select(
                    func.pg_advisory_xact_lock_shared(
                        func.hashtext(ALLOWED_CONSUMERS_LOCK)
                    )
                )
            )
            with pytest.raises(OperationalError, match="lock timeout"):
                TechnicalAssetService(session).link_output_port_to_technical_asset(
                    output_port.data_product_id,
                    technical_asset.id,
                    output_port.id,
                    actor=actor,
                )
        session.rollback()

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

    def test_to_event__reuses_loaded_output_port(self, session):
        input_port = InputPortFactory(
            consuming_abstract_data_product=None,
            consuming_identity=UserFactory(),
            status=InputPortStatus.APPROVED,
        )
        assert input_port.output_port is not None

        with recorded_selects() as queries:
            event = input_port.to_event()

        assert event.producing_data_product_id == input_port.output_port.data_product_id
        assert queries == []

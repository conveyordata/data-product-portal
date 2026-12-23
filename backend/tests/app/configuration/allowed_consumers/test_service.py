import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.configuration.allowed_consumers.service import (
    ALLOWED_CONSUMERS_LOCK,
    AllowedConsumersService,
)
from app.data_products.technical_assets.service import TechnicalAssetService
from tests import engine
from tests.factories import OutputPortFactory, TechnicalAssetFactory, UserFactory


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
            admin.execute(select(func.pg_advisory_xact_lock(ALLOWED_CONSUMERS_LOCK)))
            with pytest.raises(OperationalError, match="lock timeout"):
                ensure(AllowedConsumersService(session), output_port.id)
        session.rollback()

    def test_update_allowed_consumers__waits_while_a_consumer_is_added(self, session):
        session.execute(select(func.set_config("lock_timeout", "100ms", True)))
        with engine.connect() as owner, owner.begin():
            owner.execute(
                select(func.pg_advisory_xact_lock_shared(ALLOWED_CONSUMERS_LOCK))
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
                select(func.pg_advisory_xact_lock_shared(ALLOWED_CONSUMERS_LOCK))
            )
            with pytest.raises(OperationalError, match="lock timeout"):
                TechnicalAssetService(session).link_output_port_to_technical_asset(
                    output_port.data_product_id,
                    technical_asset.id,
                    output_port.id,
                    actor=actor,
                )
        session.rollback()

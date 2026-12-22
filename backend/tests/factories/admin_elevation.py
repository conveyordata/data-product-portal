from datetime import UTC, datetime, timedelta

import factory

from app.authorization.admin.model import AdminElevation
from tests.factories.model_factory import ModelFactory


class AdminElevationFactory(ModelFactory[AdminElevation]):
    class Meta:
        model = AdminElevation

    expiry = factory.LazyFunction(lambda: datetime.now(UTC) + timedelta(minutes=30))

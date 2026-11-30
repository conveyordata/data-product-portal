from datetime import UTC, datetime, timedelta

import factory

from app.authorization.role_assignments.global_.model import AdminElevation


class AdminElevationFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = AdminElevation

    expiry = factory.LazyFunction(lambda: datetime.now(UTC) + timedelta(minutes=30))

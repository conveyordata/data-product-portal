from sqlalchemy import update

from app.configuration.access_durations.enums import (
    AccessDurationConsumerType,
    AccessDurationType,
)
from app.configuration.access_durations.model import AccessDuration
from app.data_products.output_ports.model import OutputPort


def set_identity_duration(session, days: int) -> None:
    session.execute(
        update(AccessDuration)
        .where(AccessDuration.consumer_type == AccessDurationConsumerType.IDENTITY)
        .values(access_duration_type=AccessDurationType.TIME_BOUND, days=days)
    )
    session.execute(
        update(OutputPort).values(
            identity_access_duration_type=AccessDurationType.TIME_BOUND
        )
    )

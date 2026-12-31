from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.configuration.access_durations.enums import (
    AccessDurationConsumerType,
    AccessDurationType,
)
from app.configuration.access_durations.model import (
    AccessDuration as AccessDurationModel,
)
from app.configuration.access_durations.schema_request import AccessDurationUpdate
from app.configuration.access_durations.schema_response import AccessDuration
from app.data_products.output_ports.model import OutputPort as OutputPortModel
from app.database.database import UNFILTERED


class AccessDurationService:
    def __init__(self, db: Session):
        self.db = db

    def get_default_access_duration(
        self, consumer_type: AccessDurationConsumerType
    ) -> AccessDuration:
        access_duration = (
            self.db.query(AccessDurationModel)
            .filter(
                AccessDurationModel.consumer_type == consumer_type,
                AccessDurationModel.is_default,
            )
            .first()
        )
        if access_duration is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No default access duration found for the given consumer type.",
            )
        return access_duration

    def get_access_durations_by_type(
        self, consumer_type: AccessDurationConsumerType
    ) -> list[AccessDuration]:
        return (
            self.db.query(AccessDurationModel)
            .filter(
                AccessDurationModel.consumer_type == consumer_type,
            )
            .all()
        )

    def get_access_duration(
        self,
        consumer_type: AccessDurationConsumerType,
        access_duration_type: AccessDurationType,
    ) -> AccessDuration | None:
        return (
            self.db.query(AccessDurationModel)
            .filter(
                AccessDurationModel.consumer_type == consumer_type,
                AccessDurationModel.access_duration_type == access_duration_type,
            )
            .first()
        )

    def get_access_durations(self) -> list[AccessDuration]:
        return self.db.query(AccessDurationModel).all()

    def update_access_duration(self, access_duration: AccessDurationModel):
        self.db.add(access_duration)
        self.db.flush()
        self.db.refresh(access_duration)
        return access_duration

    def upsert_access_duration(
        self,
        consumer_type: AccessDurationConsumerType,
        update: AccessDurationUpdate,
    ) -> list[AccessDurationModel]:
        self.db.query(AccessDurationModel).filter(
            AccessDurationModel.consumer_type == consumer_type
        ).delete()

        self.db.add(
            AccessDurationModel(
                consumer_type=consumer_type,
                access_duration_type=update.access_duration_type,
                days=update.days,
                is_default=True,
            )
        )

        allowed_types = {update.access_duration_type}

        if update.alternative_allowed:
            alternative_type = (
                AccessDurationType.PERMANENT
                if update.access_duration_type == AccessDurationType.TIME_BOUND
                else AccessDurationType.TIME_BOUND
            )
            self.db.add(
                AccessDurationModel(
                    consumer_type=consumer_type,
                    access_duration_type=alternative_type,
                    days=update.alternative_days,
                    is_default=False,
                )
            )
            allowed_types.add(alternative_type)

        self._cascade_output_ports(
            consumer_type, allowed_types, update.access_duration_type
        )

        self.db.flush()
        return self.get_access_durations_by_type(consumer_type)

    def _cascade_output_ports(
        self,
        consumer_type: AccessDurationConsumerType,
        allowed_types: set[AccessDurationType],
        new_default_type: AccessDurationType,
    ) -> None:
        """Move output ports off an access duration type no longer offered."""
        match consumer_type:
            case AccessDurationConsumerType.DATA_PRODUCT:
                column = OutputPortModel.data_product_access_duration_type
            case AccessDurationConsumerType.EXPLORATION:
                column = OutputPortModel.exploration_access_duration_type
            case AccessDurationConsumerType.IDENTITY:
                column = OutputPortModel.identity_access_duration_type

        outdated_datasets = (
            self.db.scalars(
                select(OutputPortModel).where(column.notin_(allowed_types)),
                execution_options=UNFILTERED,
            )
            .unique()
            .all()
        )

        for dataset in outdated_datasets:
            setattr(dataset, column.key, new_default_type)

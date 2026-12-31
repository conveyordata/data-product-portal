from datetime import datetime, timezone
from typing import Optional, Sequence
from uuid import UUID

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.abstract_data_product.input_ports.model import InputPort as InputPortModel
from app.abstract_data_product.input_ports.model import (
    InputPortRequest as InputPortRequestModel,
)
from app.abstract_data_product.schema_request import (
    RequestInputPortsForAbstractDataProductRequestItem,
)
from app.abstract_data_product.service import AbstractDataProductService
from app.configuration.access_durations.enums import AccessDurationConsumerType
from app.configuration.allowed_consumers.service import AllowedConsumersService
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.output_ports.input_ports.service import InputPortService
from app.data_products.output_ports.model import OutputPort as OutputPortModel
from app.data_products.output_ports.model import ensure_output_port_exists
from app.database.database import UNFILTERED
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.identities.model import Identity, ensure_identity_exists
from app.identities.type import IdentityType
from app.users.model import User, ensure_user_active
from app.users.notifications.service import NotificationService

INVITE_ONLY_ERROR = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Only the owner can grant access to an Invite only Output Port",
)


class IdentityService:
    def __init__(self, db: Session):
        self.db = db
        self.abstract_data_products = AbstractDataProductService(db)

    def get_input_ports(self, identity_id: UUID) -> Sequence[InputPortModel]:
        return (
            self.db.scalars(
                select(InputPortModel)
                .join(InputPortModel.output_port)
                .where(InputPortModel.consuming_identity_id == identity_id)
                .options(
                    contains_eager(InputPortModel.output_port),
                    selectinload(InputPortModel.requests),
                )
            )
            .unique()
            .all()
        )

    def grant_output_port_access(
        self,
        identity_id: UUID,
        data_product_id: UUID,
        output_port_id: UUID,
        justification: str,
        access_mode_id: Optional[UUID],
        *,
        actor: User,
    ) -> InputPortModel:
        output_port = ensure_output_port_exists(
            output_port_id,
            self.db,
            data_product_id=data_product_id,
            options=[selectinload(OutputPortModel.data_product)],
            execution_options=UNFILTERED,
            populate_existing=True,
        )
        request = self._add_request(
            output_port,
            ensure_identity_exists(identity_id, self.db),
            justification,
            access_mode_id,
            actor=actor,
        )
        InputPortService(self.db).approve_request(
            request,
            now=datetime.now(tz=timezone.utc),
            decided_by=actor,
            decision_note="Access granted directly by output port owner",
        )
        return request.input_port

    def renew_output_port_access(
        self,
        identity_id: UUID,
        data_product_id: UUID,
        output_port_id: UUID,
        *,
        actor: User,
    ) -> UUID:
        input_port_service = InputPortService(self.db)
        input_port = input_port_service.get_link(
            data_product_id,
            output_port_id,
            None,
            execution_options=UNFILTERED,
            consuming_identity_id=identity_id,
        )
        self.abstract_data_products.ensure_not_deleting(
            input_port.output_port.data_product
        )
        self._validate_identity(ensure_identity_exists(identity_id, self.db))
        AllowedConsumersService(self.db).ensure_allows_identities(output_port_id)
        self.abstract_data_products.ensure_renewable(input_port)
        previous_request = input_port.latest_request
        request = self._create_request(
            input_port,
            previous_request.justification,
            previous_request.access_mode_id,
            requested_by=previous_request.requested_by,
        )
        input_port_service.approve_request(
            request, now=datetime.now(tz=timezone.utc), decided_by=actor
        )
        return previous_request.requested_by_id

    def request_input_ports(
        self,
        identity: Identity,
        output_ports_requested: Sequence[
            RequestInputPortsForAbstractDataProductRequestItem
        ],
        justification: str,
        background_tasks: BackgroundTasks,
        *,
        actor: User,
    ) -> list[InputPortModel]:
        input_ports = [
            self._request_input_port(
                identity,
                requested.output_port_id,
                justification,
                requested.access_mode_id,
                actor=actor,
            )
            for requested in output_ports_requested
        ]
        event_ids = EventService(self.db).create_events(
            [
                CreateEvent(
                    name=EventType.DATA_PRODUCT_DATASET_LINK_REQUESTED
                    if input_port.pending_request
                    else EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                    subject_id=input_port.output_port_id,
                    subject_type=EventEntityType.OUTPUT_PORT,
                    target_id=identity.id,
                    target_type=EventEntityType.IDENTITY,
                    actor_id=actor.id,
                )
                for input_port in input_ports
            ]
        )
        notification_service = NotificationService(self.db)
        for input_port, event_id in zip(input_ports, event_ids, strict=True):
            notification_service.notify(
                {identity.id}
                if input_port.pending_request
                else notification_service.get_identity_user_ids([identity.id]),
                event_id,
            )
        self.abstract_data_products.send_input_port_requested_emails_to_output_port_owners(
            input_ports, background_tasks, actor
        )
        return input_ports

    def _request_input_port(
        self,
        identity: Identity,
        output_port_id: UUID,
        justification: str,
        access_mode_id: Optional[UUID],
        *,
        actor: User,
    ) -> InputPortModel:
        output_port = ensure_output_port_exists(
            output_port_id,
            self.db,
            options=[selectinload(OutputPortModel.data_product)],
            populate_existing=True,
        )
        if output_port.access_function == OutputPortAccessFunction.PRIVATE:
            raise INVITE_ONLY_ERROR
        request = self._add_request(
            output_port, identity, justification, access_mode_id, actor=actor
        )
        self.abstract_data_products.auto_approve_if_allowed(request, actor)
        return request.input_port

    def _validate_identity(self, identity: Identity) -> None:
        if identity.type == IdentityType.MACHINE_USER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Machine users consume through a Data Product",
            )
        if identity.type == IdentityType.USER:
            ensure_user_active(identity.id, self.db)

    def _get_input_port(
        self, output_port: OutputPortModel, identity: Identity
    ) -> Optional[InputPortModel]:
        return self.db.scalar(
            select(InputPortModel)
            .where(
                InputPortModel.output_port_id == output_port.id,
                InputPortModel.consuming_identity_id == identity.id,
            )
            .options(selectinload(InputPortModel.requests))
            .execution_options(populate_existing=True)
        )

    def _add_request(
        self,
        output_port: OutputPortModel,
        identity: Identity,
        justification: str,
        access_mode_id: Optional[UUID],
        *,
        actor: User,
    ) -> InputPortRequestModel:
        self.abstract_data_products.ensure_not_deleting(output_port.data_product)
        self._validate_identity(identity)
        AllowedConsumersService(self.db).ensure_allows_identities(output_port.id)
        existing = self._get_input_port(output_port, identity)
        if existing and (existing.active_grant or existing.pending_request):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{identity.type} {identity.id} already has access to, or an open request for, Output Port {output_port.id}",
            )
        self.abstract_data_products.ensure_valid_access_mode(
            output_port, access_mode_id
        )
        input_port = existing or InputPortModel(
            output_port=output_port, consuming_identity=identity
        )
        return self._create_request(
            input_port, justification, access_mode_id, requested_by=actor
        )

    def _create_request(
        self,
        input_port: InputPortModel,
        justification: str,
        access_mode_id: Optional[UUID],
        *,
        requested_by: User,
    ) -> InputPortRequestModel:
        access_duration = self.abstract_data_products.resolve_access_duration(
            AccessDurationConsumerType.IDENTITY, input_port.output_port
        )
        request = InputPortRequestModel(
            justification=justification,
            requested_by=requested_by,
            requested_on=datetime.now(tz=timezone.utc),
            access_duration_type=access_duration.access_duration_type,
            requested_duration_days=access_duration.days,
            input_port=input_port,
            access_mode_id=access_mode_id,
        )
        self.db.add_all([input_port, request])
        self.db.flush()
        input_port.recompute_status()
        return request

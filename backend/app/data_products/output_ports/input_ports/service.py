from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import asc, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.base import ExecutableOption

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision,
    InputPortStatus,
    RenewalStatus,
)
from app.abstract_data_product.input_ports.model import (
    InputPort as InputPortModel,
)
from app.abstract_data_product.input_ports.model import (
    InputPortRequest as InputPortRequestModel,
)
from app.abstract_data_product.type import AbstractDataProductType
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment as DatasetRoleAssignmentModel,
)
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.allowed_consumers.service import AllowedConsumersService
from app.core.authz import Action, Authorization
from app.core.logging.posthog_analytics import (
    PosthogAnalyticsClient,
)
from app.data_products.output_ports.input_ports.schema_response import (
    OutputPortInputPort,
)
from app.data_products.output_ports.model import OutputPort
from app.data_products.output_ports.model import OutputPort as OutputPortModel
from app.data_products.output_ports.schema_response import (
    output_port_not_found_exception,
)
from app.database.database import SKIP_DATA_PRODUCT_VISIBILITY_FILTER, UNFILTERED
from app.database.visibility import acting_as, member_of, visible_ids
from app.events.enums import EventEntityType, EventType
from app.events.model import Event as EventModel
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.groups.model import Group
from app.settings import settings
from app.shared.model import utc_today
from app.users.model import User as UserModel
from app.users.model import ensure_user_active
from app.users.notifications.service import NotificationService
from app.users.schema_response import (
    InputPortRequest,
)


@dataclass
class RedactedInputPort:
    output_port_id: UUID
    consuming_abstract_data_product_id: UUID
    consuming_abstract_data_product_type: AbstractDataProductType
    status: InputPortStatus
    requested_by_id: UUID

    @staticmethod
    def of(link: InputPortModel, requested_by_id: UUID) -> "RedactedInputPort":
        consumer = link.consuming_abstract_data_product
        if consumer is None:
            raise ValueError(f"Input port {link.id} has no Data Product consumer")
        return RedactedInputPort(
            output_port_id=link.output_port_id,
            consuming_abstract_data_product_id=consumer.id,
            consuming_abstract_data_product_type=consumer.abstract_data_product_type,
            status=link.status,
            requested_by_id=requested_by_id,
        )


class InputPortService:
    def __init__(self, db: Session):
        self.db = db
        self.posthog = PosthogAnalyticsClient()

    def get_link_by_id(self, id: UUID) -> InputPortModel:
        current_link = self.db.get(InputPortModel, id)
        if not current_link:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Data product input port not found",
            )
        return current_link

    def get_link(
        self,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_data_product_id: Optional[UUID],
        execution_options: Optional[dict] = None,
        *,
        consuming_identity_id: Optional[UUID] = None,
    ) -> InputPortModel:
        consumer_filter = (
            InputPortModel.consuming_identity_id == consuming_identity_id
            if consuming_identity_id is not None
            else InputPortModel.consuming_abstract_data_product_id
            == consuming_data_product_id
        )
        current_link = self.db.scalar(
            select(InputPortModel)
            .where(
                consumer_filter,
                InputPortModel.output_port_id == output_port_id,
            )
            .join(
                OutputPort,
                OutputPort.id == InputPortModel.output_port_id,
            )
            .where(
                OutputPort.data_product_id == data_product_id,
            )
            .options(selectinload(InputPortModel.requests))
            .execution_options(**(execution_options or {})),
        )
        if not current_link:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Data product input port not found",
            )
        return current_link

    def approve_request(
        self,
        request: InputPortRequestModel,
        *,
        now: datetime,
        decided_by: Optional[UserModel] = None,
        decision_note: Optional[str] = None,
    ) -> None:
        request.valid_from = now.date()
        request.decided_on = now
        request.decided_by = decided_by
        request.decision_note = decision_note
        request.decision = InputPortRequestDecision.APPROVED

        match request.access_duration_type:
            case AccessDurationType.PERMANENT:
                request.valid_until = None
            case AccessDurationType.TIME_BOUND:
                if request.requested_duration_days is None:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Requested duration days is required for TIME_BOUND access duration type",
                    )
                request.valid_until = now.date() + timedelta(
                    days=request.requested_duration_days
                )
        request.input_port.recompute_status()
        self.db.flush()

    def approve_output_port_as_input_port(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_data_product_id: UUID,
        actor: UserModel,
        decision_note: Optional[str] = None,
    ) -> RedactedInputPort:
        current_link = self.get_link(
            data_product_id,
            output_port_id,
            consuming_data_product_id,
            execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True},
        )
        pending_request = self._pending_request(current_link)
        AllowedConsumersService(self.db).ensure_allows_data_products(output_port_id)
        self.approve_request(
            pending_request,
            now=datetime.now(timezone.utc),
            decided_by=actor,
            decision_note=decision_note,
        )
        current_link.recompute_status()

        consuming_data_product = current_link.consuming_abstract_data_product
        if consuming_data_product is None:
            raise ValueError(
                f"Input port {current_link.id} has no Data Product consumer"
            )

        self.posthog.capture(
            distinct_id=actor.id,
            event="Input Port Approved",
            properties={
                "data_product_id": str(data_product_id),
                "output_port_id": str(output_port_id),
                "consuming_data_product_id": str(consuming_data_product_id),
                "type": str(consuming_data_product.abstract_data_product_type.value),
            },
        )
        # We don't return the raw model, as it might contain sensitive information. See `SKIP_DATA_PRODUCT_VISIBILITY_FILTER`
        # used in the get_link call above. Instead, we return a dataclass with only the relevant information.
        return RedactedInputPort.of(current_link, pending_request.requested_by_id)

    def approve_identity_request(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_identity_id: UUID,
        actor: UserModel,
        decision_note: Optional[str] = None,
    ) -> UUID:
        current_link = self.get_link(
            data_product_id,
            output_port_id,
            None,
            execution_options=UNFILTERED,
            consuming_identity_id=consuming_identity_id,
        )
        pending_request = self._pending_request(current_link)
        ensure_user_active(consuming_identity_id, self.db)
        AllowedConsumersService(self.db).ensure_allows_identities(output_port_id)
        self.approve_request(
            pending_request,
            now=datetime.now(timezone.utc),
            decided_by=actor,
            decision_note=decision_note,
        )
        return pending_request.requested_by_id

    def deny_output_port_as_input_port(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_data_product_id: UUID,
        actor: UserModel,
        decision_note: str,
    ) -> RedactedInputPort:
        current_link = self.get_link(
            data_product_id,
            output_port_id,
            consuming_data_product_id,
            execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True},
        )
        self._deny_pending_request(current_link, actor, decision_note)

        # We don't return the raw model, as it might contain sensitive information. See `SKIP_DATA_PRODUCT_VISIBILITY_FILTER`
        # used in the get_link call above. Instead, we return a dataclass with only the relevant information.
        return RedactedInputPort.of(
            current_link, current_link.latest_request.requested_by_id
        )

    def deny_identity_request(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_identity_id: UUID,
        actor: UserModel,
        decision_note: str,
    ) -> UUID:
        current_link = self.get_link(
            data_product_id,
            output_port_id,
            None,
            execution_options=UNFILTERED,
            consuming_identity_id=consuming_identity_id,
        )
        self._deny_pending_request(current_link, actor, decision_note)
        return current_link.latest_request.requested_by_id

    @staticmethod
    def _deny_pending_request(
        link: InputPortModel, actor: UserModel, decision_note: str
    ) -> None:
        target = InputPortService._pending_request(
            link, "There is no pending request to deny"
        )
        target.decided_by = actor
        target.decided_on = datetime.now(timezone.utc)
        target.decision_note = decision_note
        target.decision = InputPortRequestDecision.DENIED
        link.recompute_status()

    @staticmethod
    def _pending_request(
        link: InputPortModel, missing: str = "There is no pending request"
    ) -> InputPortRequestModel:
        if link.pending_request is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=missing)
        return link.pending_request

    def revoke_output_port_as_input_port(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_data_product_id: UUID,
        actor: UserModel,
    ) -> RedactedInputPort:
        current_link = self.get_link(
            data_product_id,
            output_port_id,
            consuming_data_product_id,
            execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True},
        )
        self._revoke_active_grants(current_link, actor)
        return RedactedInputPort.of(
            current_link, current_link.latest_request.requested_by_id
        )

    def revoke_identity_access(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_identity_id: UUID,
        actor: UserModel,
    ) -> None:
        current_link = self.get_link(
            data_product_id,
            output_port_id,
            None,
            consuming_identity_id=consuming_identity_id,
        )
        self._revoke_active_grants(current_link, actor)

    @staticmethod
    def _revoke_active_grants(link: InputPortModel, actor: UserModel) -> None:
        targets = link.active_grants
        if not targets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="There is no active access to revoke",
            )
        revoked_at = datetime.now(timezone.utc)
        for target in targets:
            target.revoked_by = actor
            target.revoked_at = revoked_at
        link.recompute_status()

    def remove_output_port_as_input_port(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_data_product_id: UUID,
    ) -> RedactedInputPort:
        current_link = self.get_link(
            data_product_id,
            output_port_id,
            consuming_data_product_id,
            execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True},
        )
        result = RedactedInputPort.of(
            current_link, current_link.latest_request.requested_by_id
        )
        self.db.delete(current_link)
        self.db.flush()
        return result

    def notify_if_expiring_soon(
        self, input_port: InputPortModel, system_actor_id: UUID
    ) -> bool:
        grant = input_port.active_grant
        if (
            input_port.status != InputPortStatus.APPROVED
            or grant is None
            or grant.valid_until is None
            or input_port.renewal_status == RenewalStatus.PENDING
            or not 0
            <= (grant.valid_until - utc_today()).days
            <= settings.EXPIRING_SOON_THRESHOLD_DAYS
        ):
            return False
        identity_id = input_port.consuming_identity_id
        consumer = input_port.consuming_abstract_data_product
        if identity_id is not None:
            target_id = identity_id
            target_type = EventEntityType.IDENTITY
        elif consumer is not None:
            target_id = consumer.id
            target_type = EventEntityType.for_consumer(
                consumer.abstract_data_product_type
            )
        else:
            return False
        already_notified = self.db.scalar(
            select(
                select(EventModel.id)
                .where(
                    EventModel.name == EventType.INPUT_PORT_EXPIRING_SOON,
                    EventModel.subject_id == input_port.output_port_id,
                    EventModel.target_id == target_id,
                    EventModel.created_on >= grant.requested_on,
                )
                .exists()
            )
        )
        if already_notified:
            return False
        event_id = EventService(self.db).create_event(
            CreateEvent(
                name=EventType.INPUT_PORT_EXPIRING_SOON,
                subject_id=input_port.output_port_id,
                subject_type=EventEntityType.OUTPUT_PORT,
                target_id=target_id,
                target_type=target_type,
                actor_id=system_actor_id,
            )
        )
        notification_service = NotificationService(self.db)
        if identity_id is not None:
            notification_service.notify(
                notification_service.get_identity_user_ids([identity_id])
                | {grant.requested_by_id},
                event_id,
            )
        else:
            notification_service.create_consumer_notifications(
                consumer_id=target_id,
                event_id=event_id,
                extra_receiver_ids=[grant.requested_by_id],
            )
        return True

    def get_consuming_data_products(
        self, output_port_id: UUID, data_product_id: UUID
    ) -> Sequence[OutputPortInputPort]:

        output_port = self.db.scalar(
            select(OutputPortModel)
            .where(OutputPortModel.id == output_port_id)
            .where(OutputPortModel.data_product_id == data_product_id)
            .options(
                selectinload(OutputPortModel.data_product_links).selectinload(
                    InputPortModel.consuming_abstract_data_product
                ),
                selectinload(OutputPortModel.data_product_links).selectinload(
                    InputPortModel.requests
                ),
                selectinload(OutputPortModel.data_product_links)
                .selectinload(InputPortModel.consuming_identity)
                .selectin_polymorphic([UserModel, Group]),
            ),
            execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True},
        )
        if not output_port:
            raise output_port_not_found_exception(output_port_id)

        links = output_port.data_product_links
        seen = visible_ids(
            self.db,
            (
                link.consuming_abstract_data_product_id
                for link in links
                if link.consuming_abstract_data_product_id is not None
            ),
        )
        result = []
        for link in links:
            item = OutputPortInputPort.model_validate(link)
            if item.consuming_abstract_data_product is not None:
                item.consuming_abstract_data_product.set_redacted(
                    link.consuming_abstract_data_product_id not in seen
                )
            result.append(item)
        return result

    def get_user_pending_actions(self, user: UserModel) -> Sequence[InputPortRequest]:
        with acting_as(self.db, user.id):
            requested_associations = (
                self.db.scalars(
                    select(InputPortRequestModel)
                    .join(InputPortModel)
                    .where(
                        InputPortRequestModel.decision
                        == InputPortRequestDecision.PENDING
                    )
                    .where(
                        or_(
                            InputPortModel.output_port.has(
                                OutputPortModel.assignments.any(
                                    DatasetRoleAssignmentModel.user_id == user.id
                                )
                            ),
                            InputPortModel.output_port.has(
                                member_of(self.db, OutputPortModel.data_product_id)
                            ),
                        )
                    )
                    .options(*self._request_options())
                    .order_by(asc(InputPortRequestModel.created_on)),
                    # Skip since we will authorize and redact manually
                    execution_options=UNFILTERED,
                )
                .unique()
                .all()
            )

            authorizer = Authorization(self.db)
            return self._redact(
                a
                for a in requested_associations
                if authorizer.has_access(
                    sub=str(user.id),
                    dom=str(a.input_port.output_port.data_product.domain.id),
                    obj=str(a.input_port.output_port_id),
                    parent=str(a.input_port.output_port.data_product_id),
                    act=Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
                )
            )

    def get_user_requests(
        self, user: UserModel, hide_old_inactive: bool
    ) -> Sequence[InputPortRequest]:
        with acting_as(self.db, user.id):
            query = (
                select(InputPortRequestModel)
                .join(InputPortModel)
                .join(InputPortModel.output_port)
                .where(InputPortRequestModel.requested_by_id == user.id)
                .options(*self._request_options())
                .order_by(asc(InputPortRequestModel.requested_on))
            )

            if hide_old_inactive:
                thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
                query = query.where(
                    or_(
                        InputPortRequestModel.decision
                        == InputPortRequestDecision.PENDING,
                        InputPortRequestModel.requested_on >= thirty_days_ago,
                    )
                )

            # We skip visibility because we will redact manually
            requests = (
                self.db.scalars(
                    query, execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True}
                )
                .unique()
                .all()
            )

            return self._redact(requests)

    @staticmethod
    def _request_options() -> Sequence[ExecutableOption]:
        input_port = selectinload(InputPortRequestModel.input_port)
        return (
            input_port.selectinload(InputPortModel.requests),
            input_port.selectinload(
                InputPortModel.consuming_identity
            ).selectin_polymorphic([UserModel, Group]),
        )

    def _redact(
        self, requests: Iterable[InputPortRequestModel]
    ) -> list[InputPortRequest]:
        requests = list(requests)
        seen = visible_ids(
            self.db,
            (
                r.input_port.consuming_abstract_data_product_id
                for r in requests
                if r.input_port.consuming_abstract_data_product_id is not None
            ),
        )
        result = []
        for request in requests:
            item = InputPortRequest.model_validate(request)
            if item.input_port.consuming_abstract_data_product is not None:
                item.input_port.consuming_abstract_data_product.set_redacted(
                    request.input_port.consuming_abstract_data_product_id not in seen
                )
            result.append(item)
        return result

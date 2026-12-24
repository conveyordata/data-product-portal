from copy import deepcopy
from datetime import datetime, timezone
from typing import Optional, Sequence
from uuid import UUID

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.abstract_data_product.input_ports.enums import InputPortRequestDecision
from app.abstract_data_product.input_ports.model import (
    InputPort as InputPortModel,
)
from app.abstract_data_product.input_ports.model import (
    InputPortRequest as InputPortRequestModel,
)
from app.abstract_data_product.model import (
    AbstractDataProduct,
    ensure_abstract_data_product_exists,
)
from app.abstract_data_product.schema_request import (
    RequestInputPortsForAbstractDataProductRequestItem,
)
from app.abstract_data_product.type import AbstractDataProductType
from app.authorization.role_assignments.output_port.service import (
    RoleAssignmentService as OutputPortRoleAssignmentService,
)
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.access_durations.model import AccessDuration
from app.configuration.access_durations.service import AccessDurationService
from app.configuration.allowed_consumers.service import (
    AllowedConsumersService,
)
from app.core.authz import Action, Authorization, OutputPortResolver
from app.core.logging.posthog_analytics import (
    PosthogAnalyticsClient,
)
from app.data_products import email
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.output_ports.input_ports.service import (
    InputPortService,
    RedactedInputPort,
)
from app.data_products.output_ports.model import OutputPort as OutputPortModel
from app.data_products.output_ports.model import ensure_output_port_exists
from app.data_products.status import AbstractDataProductStatus
from app.database.database import (
    SKIP_DATA_PRODUCT_VISIBILITY_FILTER,
    UNFILTERED,
)
from app.database.visibility import restrict_to_visible_input_ports
from app.identities.model import Identity, ensure_identity_exists
from app.identities.service import get_identity_display_name
from app.identities.type import IdentityType
from app.users.model import User, ensure_user_active

ONLY_FOR_YOURSELF_ERROR = HTTPException(
    status_code=status.HTTP_403_FORBIDDEN,
    detail="You can only request access for yourself",
)


class AbstractDataProductService:
    def __init__(self, db: Session):
        self.db = db
        self.posthog = PosthogAnalyticsClient()

    def _ensure_not_deleting(self, adp: AbstractDataProduct) -> None:
        if adp.status == AbstractDataProductStatus.DELETING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{adp.abstract_data_product_type.value} '{adp.name}' is pending deletion and cannot be modified",
            )

    def get_input_ports(self, data_product_id: UUID) -> Sequence[InputPortModel]:
        ensure_abstract_data_product_exists(data_product_id, self.db)
        query = restrict_to_visible_input_ports(
            self.db,
            select(InputPortModel)
            .join(InputPortModel.output_port)
            .options(
                contains_eager(InputPortModel.output_port),
                selectinload(InputPortModel.requests),
            )
            .filter(
                InputPortModel.consuming_abstract_data_product_id == data_product_id
            ),
            data_product_id,
        )
        return self.db.scalars(query).unique().all()

    def _ensure_allowed_for_data_products(self, output_port: OutputPortModel) -> None:
        AllowedConsumersService(self.db).ensure_allows_data_products(output_port.id)

    def _resolve_access_duration(
        self, adp: AbstractDataProduct, output_port: OutputPortModel
    ) -> AccessDuration:
        access_duration_type = self.get_access_duration_type(
            output_port=output_port,
            abstract_data_product_type=adp.abstract_data_product_type,
        )
        access_duration = AccessDurationService(self.db).get_access_duration(
            adp.abstract_data_product_type, access_duration_type
        )
        if access_duration is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(
                    "No access duration is configured for "
                    f"{adp.abstract_data_product_type.value} access to this output port"
                ),
            )
        return access_duration

    def get_access_duration_type(
        self,
        output_port: OutputPortModel,
        abstract_data_product_type: AbstractDataProductType,
    ) -> AccessDurationType:
        match abstract_data_product_type:
            case AbstractDataProductType.DATA_PRODUCT:
                return output_port.data_product_access_duration_type
            case AbstractDataProductType.EXPLORATION:
                return output_port.exploration_access_duration_type
            case _:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=(
                        "Unsupported abstract data product type: "
                        f"{abstract_data_product_type}"
                    ),
                )

    def _create_request(
        self,
        adp: AbstractDataProduct,
        output_port: OutputPortModel,
        input_port: InputPortModel,
        justification: str,
        access_mode_id: Optional[UUID] = None,
        direct_grant: bool = False,
        *,
        actor: User,
    ) -> InputPortModel:
        self._ensure_allowed_for_data_products(output_port)
        access_duration = self._resolve_access_duration(adp, output_port)
        request = InputPortRequestModel(
            justification=justification,
            requested_by=actor,
            requested_on=datetime.now(tz=timezone.utc),
            access_duration_type=access_duration.access_duration_type,
            requested_duration_days=access_duration.days,
            input_port=input_port,
            access_mode_id=access_mode_id,
        )
        self.db.add(request)
        self.db.flush()
        if (
            direct_grant
            or output_port.access_function == OutputPortAccessFunction.UNRESTRICTED
        ):
            InputPortService(self.db).approve_request(
                request,
                now=datetime.now(tz=timezone.utc),
                decided_by=actor if direct_grant else None,
                decision_note="Access granted directly by output port owner"
                if direct_grant
                else "Auto approved for unrestricted output port",
            )
        else:
            request.decision = InputPortRequestDecision.PENDING
        input_port.recompute_status()

        if request.decision == InputPortRequestDecision.APPROVED:
            self.posthog.capture(
                distinct_id=actor.id,
                event="Input Port Approved",
                properties={
                    "data_product_id": str(output_port.data_product_id),
                    "output_port_id": str(output_port.id),
                    "consuming_data_product_id": str(adp.id),
                    "type": str(adp.abstract_data_product_type.value),
                },
            )
        return input_port

    def _auto_approval(
        self, output_port: OutputPortModel, actor: User
    ) -> Optional[tuple[Optional[User], str]]:
        if output_port.access_function == OutputPortAccessFunction.UNRESTRICTED:
            return None, "Auto approved for unrestricted output port"
        context = OutputPortResolver.context(self.db, output_port.id)
        if Authorization(self.db).has_role_access(
            sub=str(actor.id),
            dom=context.domain_id,
            obj=context.object_id,
            parent=context.parent_id,
            act=Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
        ):
            return (
                actor,
                "Auto approved because the requester can approve requests for this Output Port",
            )
        return None

    def _add_single_input_port(
        self,
        adp: AbstractDataProduct,
        output_port_id: UUID,
        justification: str,
        access_mode_id: Optional[UUID] = None,
        data_product_id: Optional[UUID] = None,
        direct_grant: bool = False,
        *,
        actor: User,
    ) -> InputPortModel:
        output_port = ensure_output_port_exists(
            output_port_id,
            self.db,
            data_product_id=data_product_id,
            options=[
                selectinload(OutputPortModel.data_product_links)
                .selectinload(InputPortModel.consuming_abstract_data_product)
                .selectinload(AbstractDataProduct.input_ports),
            ],
            populate_existing=True,
        )
        self._ensure_not_deleting(adp)
        self._ensure_not_deleting(output_port.data_product)
        existing = next(
            (link for link in adp.input_ports if link.output_port_id == output_port.id),
            None,
        )
        if existing:
            if direct_grant:
                self.db.refresh(existing, ["requests"])
            if not direct_grant or existing.active_grant or existing.pending_request:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Input port connection to Output Port ({output_port_id}) already exists in {adp.abstract_data_product_type} {adp.id}",
                )
        if output_port.data_product_id == adp.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot link own output port to data product",
            )
        if (
            adp.abstract_data_product_type == AbstractDataProductType.EXPLORATION
            and output_port.access_function == OutputPortAccessFunction.PRIVATE
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explorations cannot consume Invite only output ports",
            )

        self._ensure_valid_access_mode(output_port, access_mode_id)

        input_port = existing or InputPortModel(
            output_port=output_port,
            output_port_id=output_port_id,
            consuming_abstract_data_product=adp,
        )
        self._create_request(
            adp,
            output_port,
            input_port,
            justification,
            access_mode_id=access_mode_id,
            direct_grant=direct_grant,
            actor=actor,
        )
        if not existing:
            adp.input_ports.append(input_port)
        return input_port

    @staticmethod
    def _ensure_valid_access_mode(
        output_port: OutputPortModel, access_mode_id: Optional[UUID]
    ) -> None:
        if output_port.access_modes and not access_mode_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Can not request access to this output port without specifying an access mode",
            )
        if access_mode_id and access_mode_id not in [
            op.id for op in output_port.access_modes
        ]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The specified access mode does not exist",
            )

    def grant_output_port_access_to_identity(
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
        self._ensure_not_deleting(output_port.data_product)
        identity = self._get_consuming_identity(identity_id)
        AllowedConsumersService(self.db).ensure_allows_identities(output_port.id)
        existing = self._identity_input_port(output_port, identity)
        if existing and (existing.active_grant or existing.pending_request):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{identity.type} {identity.id} already has access to Output Port {output_port.id}",
            )
        self._ensure_valid_access_mode(output_port, access_mode_id)
        request = self._add_identity_request(
            existing
            or InputPortModel(output_port=output_port, consuming_identity=identity),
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

    def request_input_ports_for_identities(
        self,
        identity_ids: Sequence[UUID],
        output_ports_requested: Sequence[
            RequestInputPortsForAbstractDataProductRequestItem
        ],
        justification: str,
        *,
        actor: User,
    ) -> list[InputPortModel]:
        if set(identity_ids) != {actor.id}:
            raise ONLY_FOR_YOURSELF_ERROR
        identities = [self._get_consuming_identity(id) for id in sorted(identity_ids)]
        input_ports = [
            self._request_input_port_for_identity(
                identity,
                requested.output_port_id,
                justification,
                requested.access_mode_id,
                actor=actor,
            )
            for requested in output_ports_requested
            for identity in identities
        ]
        return [input_port for input_port in input_ports if input_port]

    def _request_input_port_for_identity(
        self,
        identity: Identity,
        output_port_id: UUID,
        justification: str,
        access_mode_id: Optional[UUID],
        *,
        actor: User,
    ) -> Optional[InputPortModel]:
        output_port = ensure_output_port_exists(
            output_port_id,
            self.db,
            options=[selectinload(OutputPortModel.data_product)],
            execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True},
            populate_existing=True,
        )
        existing = self._identity_input_port(output_port, identity)
        if existing and (existing.active_grant or existing.pending_request):
            return None
        self._ensure_not_deleting(output_port.data_product)
        if output_port.access_function == OutputPortAccessFunction.PRIVATE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only the owner can grant access to an Invite only Output Port",
            )
        AllowedConsumersService(self.db).ensure_allows_identities(output_port.id)
        self._ensure_valid_access_mode(output_port, access_mode_id)
        request = self._add_identity_request(
            existing
            or InputPortModel(output_port=output_port, consuming_identity=identity),
            justification,
            access_mode_id,
            actor=actor,
        )
        approval = self._auto_approval(output_port, actor)
        if approval:
            decided_by, decision_note = approval
            InputPortService(self.db).approve_request(
                request,
                now=datetime.now(tz=timezone.utc),
                decided_by=decided_by,
                decision_note=decision_note,
            )
        else:
            request.input_port.recompute_status()
        return request.input_port

    def _get_consuming_identity(self, identity_id: UUID) -> Identity:
        identity = ensure_identity_exists(identity_id, self.db)
        if identity.type == IdentityType.MACHINE_USER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Machine users consume through a Data Product",
            )
        if identity.type == IdentityType.USER:
            ensure_user_active(identity.id, self.db)
        return identity

    def _identity_input_port(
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

    def _add_identity_request(
        self,
        input_port: InputPortModel,
        justification: str,
        access_mode_id: Optional[UUID],
        *,
        actor: User,
    ) -> InputPortRequestModel:
        request = InputPortRequestModel(
            justification=justification,
            requested_by=actor,
            requested_on=datetime.now(tz=timezone.utc),
            access_duration_type=AccessDurationType.PERMANENT,
            input_port=input_port,
            access_mode_id=access_mode_id,
        )
        self.db.add_all([input_port, request])
        self.db.flush()
        return request

    def _renew_single_input_port(
        self,
        adp: AbstractDataProduct,
        output_port_id: UUID,
        *,
        actor: User,
    ) -> InputPortModel:
        output_port = ensure_output_port_exists(
            output_port_id,
            self.db,
            options=[
                selectinload(OutputPortModel.data_product_links)
                .selectinload(InputPortModel.consuming_abstract_data_product)
                .selectinload(AbstractDataProduct.input_ports),
                selectinload(OutputPortModel.data_product),
            ],
            execution_options=UNFILTERED,
        )
        self._ensure_not_deleting(adp)
        self._ensure_not_deleting(output_port.data_product)
        existing = next(
            (link for link in adp.input_ports if link.output_port_id == output_port.id),
            None,
        )
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Input port connection to Output Port ({output_port_id}) not found in {adp.abstract_data_product_type} {adp.id}",
            )
        if existing.pending_request is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A request is already pending for this input port",
            )
        if (
            existing.active_grant is not None
            and existing.active_grant.valid_until is None
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This input port already has permanent access; there is nothing to renew",
            )

        justification = existing.latest_request.justification
        access_mode_id = existing.latest_request.access_mode_id
        return self._create_request(
            adp,
            output_port,
            existing,
            justification,
            actor=actor,
            access_mode_id=access_mode_id,
        )

    def _get_adp_with_input_ports(self, id: UUID) -> AbstractDataProduct:
        adp = self.db.get(
            AbstractDataProduct,
            id,
            options=[
                selectinload(AbstractDataProduct.input_ports).options(
                    selectinload(InputPortModel.requests),
                    selectinload(InputPortModel.output_port),
                ),
            ],
            populate_existing=True,
            execution_options=UNFILTERED,
        )
        if not adp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Abstract data product {id} not found",
            )
        return adp

    def request_input_ports(
        self,
        id: UUID,
        output_ports_requested: list[
            RequestInputPortsForAbstractDataProductRequestItem
        ],
        justification: str,
        *,
        actor: User,
    ) -> list[InputPortModel]:
        adp = self._get_adp_with_input_ports(id)
        input_ports = [
            self._add_single_input_port(
                adp,
                requested.output_port_id,
                justification,
                access_mode_id=requested.access_mode_id,
                actor=actor,
            )
            for requested in output_ports_requested
        ]
        self.db.flush()
        return input_ports

    def grant_output_port_access(
        self,
        consumer_id: UUID,
        data_product_id: UUID,
        output_port_id: UUID,
        justification: str,
        access_mode_id: Optional[UUID],
        *,
        actor: User,
    ) -> InputPortModel:
        return self._add_single_input_port(
            self._get_adp_with_input_ports(consumer_id),
            output_port_id,
            justification,
            access_mode_id=access_mode_id,
            data_product_id=data_product_id,
            direct_grant=True,
            actor=actor,
        )

    def renew_input_port(
        self,
        id: UUID,
        output_port_id: UUID,
        *,
        actor: User,
    ) -> InputPortModel:
        adp = self._get_adp_with_input_ports(id)
        input_port = self._renew_single_input_port(adp, output_port_id, actor=actor)
        self.db.flush()
        return input_port

    def renew_output_port_as_input_port(
        self,
        *,
        data_product_id: UUID,
        output_port_id: UUID,
        consuming_data_product_id: UUID,
        actor: User,
    ) -> RedactedInputPort:
        input_port_service = InputPortService(self.db)
        current_link = input_port_service.get_link(
            data_product_id,
            output_port_id,
            consuming_data_product_id,
            execution_options={SKIP_DATA_PRODUCT_VISIBILITY_FILTER: True},
        )
        self._ensure_not_deleting(current_link.consuming_abstract_data_product)
        self._ensure_not_deleting(current_link.output_port.data_product)
        if current_link.pending_request is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A request is already pending for this input port",
            )
        active_grant = current_link.active_grant
        if active_grant is not None and active_grant.valid_until is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This input port already has permanent access; there is nothing to renew",
            )

        self._ensure_allowed_for_data_products(current_link.output_port)
        previous_request = current_link.latest_request
        access_duration = self._resolve_access_duration(
            current_link.consuming_abstract_data_product, current_link.output_port
        )
        now = datetime.now(timezone.utc)
        request = InputPortRequestModel(
            justification=previous_request.justification,
            requested_by_id=previous_request.requested_by_id,
            requested_on=now,
            access_duration_type=access_duration.access_duration_type,
            requested_duration_days=access_duration.days,
            input_port=current_link,
            access_mode_id=previous_request.access_mode_id,
        )
        self.db.add(request)
        self.db.flush()
        input_port_service.approve_request(request, now=now, decided_by=actor)

        self.posthog.capture(
            distinct_id=actor.id,
            event="Input Port Approved",
            properties={
                "data_product_id": str(data_product_id),
                "output_port_id": str(output_port_id),
                "consuming_data_product_id": str(consuming_data_product_id),
                "type": str(
                    current_link.consuming_abstract_data_product.abstract_data_product_type.value
                ),
            },
        )
        return RedactedInputPort.of(current_link, previous_request.requested_by_id)

    def _get_input_port(self, id: UUID, output_port_id: UUID) -> InputPortModel:
        ensure_output_port_exists(output_port_id, self.db, execution_options=UNFILTERED)
        adp = self._get_adp_with_input_ports(id)
        input_port = next(
            (
                input_port
                for input_port in adp.input_ports
                if input_port.output_port_id == output_port_id
            ),
            None,
        )
        if not input_port:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Input port connection to Output Port ({output_port_id}) not found in {adp.abstract_data_product_type} {id}",
            )
        return input_port

    def revoke_input_port(
        self,
        id: UUID,
        output_port_id: UUID,
        *,
        actor: User,
    ) -> InputPortModel:
        input_port = self._get_input_port(id, output_port_id)
        targets = input_port.active_grants
        if not targets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="There is no active access to revoke",
            )

        revoked_at = datetime.now(tz=timezone.utc)
        for target in targets:
            target.revoked_by = actor
            target.revoked_at = revoked_at
        input_port.recompute_status()
        self.db.flush()
        return input_port

    def cancel_input_port_request(
        self,
        id: UUID,
        output_port_id: UUID,
        *,
        actor: User,
    ) -> InputPortModel:
        input_port = self._get_input_port(id, output_port_id)
        target = input_port.pending_request
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="There is no pending request to cancel",
            )

        target.decided_by = actor
        target.decided_on = datetime.now(tz=timezone.utc)
        target.decision = InputPortRequestDecision.CANCELLED
        input_port.recompute_status()
        self.db.flush()
        return input_port

    def remove_input_port(
        self,
        id: UUID,
        output_port_id: UUID,
    ) -> InputPortModel:
        input_port = self._get_input_port(id, output_port_id)
        self.db.delete(input_port)
        self.db.flush()
        return input_port

    def send_input_port_requested_emails_to_output_port_owners(
        self,
        input_ports: list[InputPortModel],
        background_tasks: BackgroundTasks,
        actor: User,
    ):
        for input_port in input_ports:
            if input_port.pending_request is not None:
                approvers = OutputPortRoleAssignmentService(
                    self.db
                ).users_with_authz_action(
                    input_port.output_port_id,
                    Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
                )
                other_approvers = [a for a in approvers if a != actor]
                if other_approvers:
                    background_tasks.add_task(
                        email.send_dataset_link_email(
                            get_identity_display_name(input_port.consuming_identity)
                            if input_port.consuming_identity
                            else input_port.data_product_consumer.name,
                            "User" if input_port.consuming_identity else "Data Product",
                            input_port.output_port,
                            requester=deepcopy(actor),
                            approvers=[
                                deepcopy(approver) for approver in other_approvers
                            ],
                        )
                    )

    def _get_locked(self, id: UUID) -> AbstractDataProduct:
        # Serializes finalizer and deletion updates until the transaction commits
        return ensure_abstract_data_product_exists(
            id,
            self.db,
            with_for_update={"of": AbstractDataProduct},
            populate_existing=True,
        )

    def add_finalizer(self, id: UUID, finalizer: str) -> AbstractDataProduct:
        """Add a finalizer to the abstract data product.

        Finalizers block deletion until they are all removed.
        """
        adp = self._get_locked(id)
        if adp.status == AbstractDataProductStatus.DELETING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{adp.abstract_data_product_type.value} '{adp.name}' is already pending deletion",
            )
        if finalizer in (adp.finalizers or []):
            return adp
        adp.finalizers = list(adp.finalizers or []) + [finalizer]
        self.db.flush()
        return adp

    def mark_for_deletion(self, id: UUID) -> bool:
        """Mark the abstract data product as pending deletion.

        Returns True if deletion can proceed immediately (no finalizers),
        False if it has been marked as DELETING and must wait for finalizers.
        """
        adp = self._get_locked(id)
        if not adp.finalizers:
            return True
        adp.status = AbstractDataProductStatus.DELETING
        self.db.flush()
        return False

    def remove_finalizer(self, id: UUID, finalizer: str) -> bool:
        """Remove a finalizer from the abstract data product.

        Returns True if the caller should now perform the actual deletion
        (i.e., deletion_status is DELETING and no finalizers remain).
        """
        adp = self._get_locked(id)
        current = list(adp.finalizers or [])
        if finalizer not in current:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Finalizer '{finalizer}' not found",
            )
        current.remove(finalizer)
        adp.finalizers = current
        self.db.flush()
        return adp.status == AbstractDataProductStatus.DELETING and not current

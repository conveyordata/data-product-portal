from collections import defaultdict
from typing import Collection, Iterable, cast
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Select, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectin_polymorphic

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision,
    InputPortStatus,
)
from app.abstract_data_product.input_ports.model import InputPort, InputPortRequest
from app.abstract_data_product.model import AbstractDataProduct
from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.configuration.allowed_consumers.model import TechnicalAssetTypeAllowedConsumers
from app.data_products.output_port_technical_assets_link.model import (
    TechnicalAssetOutputPortAssociation,
)
from app.data_products.technical_assets.model import (
    TechnicalAsset as TechnicalAssetModel,
)
from app.database.database import UNFILTERED
from app.database.deps import DbSession
from app.groups.model import Group
from app.identities.model import Identity
from app.identities.service import get_identity_display_name
from app.plugins.registry import plugin_registry
from app.shared.model import utcnow
from app.technical_asset_configuration.base_model import TechnicalAssetConfiguration
from app.users.model import User

DEFAULT_ALLOWED_CONSUMERS = AllowedConsumers.ALL

TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Technical asset type does not exist or is not enabled",
)


OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="This Output Port can't be consumed by Data Products and Explorations",
)


OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="This Output Port can't be consumed by users and groups",
)


CONSUMERS_CUT_OFF_MESSAGE = "This would cut off current consumers"
NAMED_CONSUMERS = 5


def consumers_cut_off_error(visible_names: list[str], total: int) -> HTTPException:
    named = visible_names[:NAMED_CONSUMERS]
    unnamed = total - len(named)
    if not named:
        listed = f"{unnamed} you can't see"
    elif unnamed:
        listed = f"{', '.join(named)} and {unnamed} more"
    else:
        listed = ", ".join(named)
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"{CONSUMERS_CUT_OFF_MESSAGE}: {listed}",
    )


CONSUMERS_CUT_OFF_ERROR = consumers_cut_off_error(["Sales Forecast"], 3)


def _is_current_consumer():
    return or_(
        InputPort.status.in_([InputPortStatus.PENDING, InputPortStatus.APPROVED]),
        InputPort.requests.any(
            InputPortRequest.decision == InputPortRequestDecision.PENDING
        ),
    )


# UNFILTERED: these checks must also count what the user can't see, or a hidden
# Technical Asset or consumer would bypass them. Never return hidden names.
class AllowedConsumersService:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get_allowed_consumers(
        self, technical_asset_types: Iterable[str]
    ) -> dict[str, AllowedConsumers]:
        types = set(technical_asset_types)
        saved = {
            row.technical_asset_type: AllowedConsumers(row.allowed_consumers)
            for row in self.db.scalars(
                select(TechnicalAssetTypeAllowedConsumers).where(
                    TechnicalAssetTypeAllowedConsumers.technical_asset_type.in_(types)
                )
            )
        }
        return {
            technical_asset_type: saved.get(
                technical_asset_type, DEFAULT_ALLOWED_CONSUMERS
            )
            for technical_asset_type in types
        }

    def _linked_types(self) -> Select[str, UUID]:
        return cast(
            "Select[str, UUID]",
            select(
                TechnicalAssetConfiguration.configuration_type,
                TechnicalAssetOutputPortAssociation.output_port_id,
            )
            .join(
                TechnicalAssetModel,
                TechnicalAssetModel.configuration_id == TechnicalAssetConfiguration.id,
            )
            .join(
                TechnicalAssetOutputPortAssociation,
                TechnicalAssetOutputPortAssociation.technical_asset_id
                == TechnicalAssetModel.id,
            ),
        )

    def get_output_port_allowed_consumers(
        self, output_port_id: UUID
    ) -> AllowedConsumers:
        return self.get_allowed_consumers_by_output_port([output_port_id])[
            output_port_id
        ]

    def get_allowed_consumers_by_output_port(
        self, output_port_ids: Collection[UUID]
    ) -> dict[UUID, AllowedConsumers]:
        links = self.db.execute(
            self._linked_types().where(
                TechnicalAssetOutputPortAssociation.output_port_id.in_(output_port_ids)
            ),
            execution_options=UNFILTERED,
        ).all()
        allowed_consumers_by_type = self.get_allowed_consumers(
            {link.configuration_type for link in links}
        )
        types: dict[UUID, list[str]] = defaultdict(list)
        for link in links:
            types[link.output_port_id].append(link.configuration_type)
        return {
            output_port_id: AllowedConsumers.strictest(
                [allowed_consumers_by_type[type_] for type_ in types[output_port_id]]
            )
            for output_port_id in output_port_ids
        }

    def ensure_allows_data_products(self, output_port_id: UUID) -> None:
        if not self.get_output_port_allowed_consumers(
            output_port_id
        ).allows_data_products:
            raise OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR

    def ensure_allows_identities(self, output_port_id: UUID) -> None:
        if not self.get_output_port_allowed_consumers(output_port_id).allows_identities:
            raise OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR

    def _allowed_consumers_by_output_port_after_update(
        self, technical_asset_type: str, allowed_consumers: AllowedConsumers
    ) -> dict[UUID, AllowedConsumers]:
        affected_output_port_ids = (
            self._linked_types()
            .where(
                TechnicalAssetConfiguration.configuration_type == technical_asset_type
            )
            .with_only_columns(TechnicalAssetOutputPortAssociation.output_port_id)
        )
        linked_types_of_affected_output_ports = self.db.execute(
            self._linked_types().where(
                TechnicalAssetOutputPortAssociation.output_port_id.in_(
                    affected_output_port_ids
                )
            ),
            execution_options=UNFILTERED,
        ).all()

        allowed_consumers_by_type = self.get_allowed_consumers(
            {link.configuration_type for link in linked_types_of_affected_output_ports}
        )
        allowed_consumers_by_type[technical_asset_type] = allowed_consumers

        allowed_consumers_per_output_port: dict[UUID, list[AllowedConsumers]] = (
            defaultdict(list)
        )
        for link in linked_types_of_affected_output_ports:
            allowed_consumers_per_output_port[link.output_port_id].append(
                allowed_consumers_by_type[link.configuration_type]
            )

        return {
            output_port_id: AllowedConsumers.strictest(values)
            for output_port_id, values in allowed_consumers_per_output_port.items()
        }

    def ensure_no_consumers_cut_off(
        self, allowed_consumers_by_output_port: dict[UUID, AllowedConsumers]
    ) -> None:
        cut_off_for_data_products = [
            output_port_id
            for output_port_id, allowed_consumers in allowed_consumers_by_output_port.items()
            if not allowed_consumers.allows_data_products
        ]
        cut_off_for_identities = [
            output_port_id
            for output_port_id, allowed_consumers in allowed_consumers_by_output_port.items()
            if not allowed_consumers.allows_identities
        ]
        data_products = (
            select(AbstractDataProduct.id, AbstractDataProduct.name)
            .join(
                InputPort,
                InputPort.consuming_abstract_data_product_id == AbstractDataProduct.id,
            )
            .where(
                InputPort.output_port_id.in_(cut_off_for_data_products),
                _is_current_consumer(),
            )
            .distinct()
        )
        identities = (
            self.db.scalars(
                select(Identity)
                .options(selectin_polymorphic(Identity, [User, Group]))
                .join(InputPort, InputPort.consuming_identity_id == Identity.id)
                .where(
                    InputPort.output_port_id.in_(cut_off_for_identities),
                    _is_current_consumer(),
                )
            )
            .unique()
            .all()
        )
        total = len(
            self.db.execute(data_products, execution_options=UNFILTERED).all()
        ) + len(identities)
        if total:
            visible_names = sorted(
                [row.name for row in self.db.execute(data_products)]
                + [get_identity_display_name(identity) for identity in identities]
            )
            raise consumers_cut_off_error(visible_names, total)

    def update_allowed_consumers(
        self, technical_asset_type: str, allowed_consumers: AllowedConsumers
    ) -> AllowedConsumers:
        if technical_asset_type not in {
            plugin.name for plugin in plugin_registry.enabled()
        }:
            raise TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR
        self.ensure_no_consumers_cut_off(
            self._allowed_consumers_by_output_port_after_update(
                technical_asset_type, allowed_consumers
            )
        )
        stmt = insert(TechnicalAssetTypeAllowedConsumers).values(
            technical_asset_type=technical_asset_type,
            allowed_consumers=allowed_consumers,
        )
        self.db.execute(
            stmt.on_conflict_do_update(
                index_elements=[
                    TechnicalAssetTypeAllowedConsumers.technical_asset_type
                ],
                set_={
                    "allowed_consumers": stmt.excluded.allowed_consumers,
                    "updated_on": utcnow(),
                },
            )
        )
        return allowed_consumers

from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.data_quality_status import DataQualityStatus

T = TypeVar("T", bound="GovernanceQualityObservation")


@_attrs_define
class GovernanceQualityObservation:
    """
    Attributes:
        output_port_id (UUID):
        summary_id (None | UUID):
        reported_at (datetime.datetime | None):
        overall_status (DataQualityStatus | None):
    """

    output_port_id: UUID
    summary_id: None | UUID
    reported_at: datetime.datetime | None
    overall_status: DataQualityStatus | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        output_port_id = str(self.output_port_id)

        summary_id: None | str
        if isinstance(self.summary_id, UUID):
            summary_id = str(self.summary_id)
        else:
            summary_id = self.summary_id

        reported_at: None | str
        if isinstance(self.reported_at, datetime.datetime):
            reported_at = self.reported_at.isoformat()
        else:
            reported_at = self.reported_at

        overall_status: None | str
        if isinstance(self.overall_status, DataQualityStatus):
            overall_status = self.overall_status.value
        else:
            overall_status = self.overall_status

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "output_port_id": output_port_id,
                "summary_id": summary_id,
                "reported_at": reported_at,
                "overall_status": overall_status,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        output_port_id = UUID(d.pop("output_port_id"))

        def _parse_summary_id(data: object) -> None | UUID:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                summary_id_type_0 = UUID(data)

                return summary_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | UUID, data)

        summary_id = _parse_summary_id(d.pop("summary_id"))

        def _parse_reported_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                reported_at_type_0 = datetime.datetime.fromisoformat(data)

                return reported_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        reported_at = _parse_reported_at(d.pop("reported_at"))

        def _parse_overall_status(data: object) -> DataQualityStatus | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                overall_status_type_0 = DataQualityStatus(data)

                return overall_status_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DataQualityStatus | None, data)

        overall_status = _parse_overall_status(d.pop("overall_status"))

        governance_quality_observation = cls(
            output_port_id=output_port_id,
            summary_id=summary_id,
            reported_at=reported_at,
            overall_status=overall_status,
        )

        governance_quality_observation.additional_properties = d
        return governance_quality_observation

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties

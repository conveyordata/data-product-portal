from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.check_key import CheckKey
from ..models.check_reason import CheckReason
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.governance_quality_observation import GovernanceQualityObservation


T = TypeVar("T", bound="GovernanceCheckResponse")


@_attrs_define
class GovernanceCheckResponse:
    """
    Attributes:
        key (CheckKey):
        redacted (bool):
        earned_fraction (float | None | Unset):
        reason (CheckReason | None | Unset):
        observed_at (datetime.datetime | None | Unset):
        observed_count (int | None | Unset):
        eligible_count (int | None | Unset):
        output_port_ids (list[UUID] | None | Unset):
        quality_observations (list[GovernanceQualityObservation] | None | Unset):
    """

    key: CheckKey
    redacted: bool
    earned_fraction: float | None | Unset = UNSET
    reason: CheckReason | None | Unset = UNSET
    observed_at: datetime.datetime | None | Unset = UNSET
    observed_count: int | None | Unset = UNSET
    eligible_count: int | None | Unset = UNSET
    output_port_ids: list[UUID] | None | Unset = UNSET
    quality_observations: list[GovernanceQualityObservation] | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        key = self.key.value

        redacted = self.redacted

        earned_fraction: float | None | Unset
        if isinstance(self.earned_fraction, Unset):
            earned_fraction = UNSET
        else:
            earned_fraction = self.earned_fraction

        reason: None | str | Unset
        if isinstance(self.reason, Unset):
            reason = UNSET
        elif isinstance(self.reason, CheckReason):
            reason = self.reason.value
        else:
            reason = self.reason

        observed_at: None | str | Unset
        if isinstance(self.observed_at, Unset):
            observed_at = UNSET
        elif isinstance(self.observed_at, datetime.datetime):
            observed_at = self.observed_at.isoformat()
        else:
            observed_at = self.observed_at

        observed_count: int | None | Unset
        if isinstance(self.observed_count, Unset):
            observed_count = UNSET
        else:
            observed_count = self.observed_count

        eligible_count: int | None | Unset
        if isinstance(self.eligible_count, Unset):
            eligible_count = UNSET
        else:
            eligible_count = self.eligible_count

        output_port_ids: list[str] | None | Unset
        if isinstance(self.output_port_ids, Unset):
            output_port_ids = UNSET
        elif isinstance(self.output_port_ids, list):
            output_port_ids = []
            for output_port_ids_type_0_item_data in self.output_port_ids:
                output_port_ids_type_0_item = str(output_port_ids_type_0_item_data)
                output_port_ids.append(output_port_ids_type_0_item)

        else:
            output_port_ids = self.output_port_ids

        quality_observations: list[dict[str, Any]] | None | Unset
        if isinstance(self.quality_observations, Unset):
            quality_observations = UNSET
        elif isinstance(self.quality_observations, list):
            quality_observations = []
            for quality_observations_type_0_item_data in self.quality_observations:
                quality_observations_type_0_item = (
                    quality_observations_type_0_item_data.to_dict()
                )
                quality_observations.append(quality_observations_type_0_item)

        else:
            quality_observations = self.quality_observations

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "key": key,
                "redacted": redacted,
            }
        )
        if earned_fraction is not UNSET:
            field_dict["earned_fraction"] = earned_fraction
        if reason is not UNSET:
            field_dict["reason"] = reason
        if observed_at is not UNSET:
            field_dict["observed_at"] = observed_at
        if observed_count is not UNSET:
            field_dict["observed_count"] = observed_count
        if eligible_count is not UNSET:
            field_dict["eligible_count"] = eligible_count
        if output_port_ids is not UNSET:
            field_dict["output_port_ids"] = output_port_ids
        if quality_observations is not UNSET:
            field_dict["quality_observations"] = quality_observations

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.governance_quality_observation import (
            GovernanceQualityObservation,  # noqa: PLC0415
        )

        d = dict(src_dict)
        key = CheckKey(d.pop("key"))

        redacted = d.pop("redacted")

        def _parse_earned_fraction(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        earned_fraction = _parse_earned_fraction(d.pop("earned_fraction", UNSET))

        def _parse_reason(data: object) -> CheckReason | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                reason_type_0 = CheckReason(data)

                return reason_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(CheckReason | None | Unset, data)

        reason = _parse_reason(d.pop("reason", UNSET))

        def _parse_observed_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                observed_at_type_0 = datetime.datetime.fromisoformat(data)

                return observed_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        observed_at = _parse_observed_at(d.pop("observed_at", UNSET))

        def _parse_observed_count(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        observed_count = _parse_observed_count(d.pop("observed_count", UNSET))

        def _parse_eligible_count(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        eligible_count = _parse_eligible_count(d.pop("eligible_count", UNSET))

        def _parse_output_port_ids(data: object) -> list[UUID] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                output_port_ids_type_0 = []
                _output_port_ids_type_0 = data
                for output_port_ids_type_0_item_data in _output_port_ids_type_0:
                    output_port_ids_type_0_item = UUID(output_port_ids_type_0_item_data)

                    output_port_ids_type_0.append(output_port_ids_type_0_item)

                return output_port_ids_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[UUID] | None | Unset, data)

        output_port_ids = _parse_output_port_ids(d.pop("output_port_ids", UNSET))

        def _parse_quality_observations(
            data: object,
        ) -> list[GovernanceQualityObservation] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                quality_observations_type_0 = []
                _quality_observations_type_0 = data
                for (
                    quality_observations_type_0_item_data
                ) in _quality_observations_type_0:
                    quality_observations_type_0_item = (
                        GovernanceQualityObservation.from_dict(
                            quality_observations_type_0_item_data
                        )
                    )

                    quality_observations_type_0.append(quality_observations_type_0_item)

                return quality_observations_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[GovernanceQualityObservation] | None | Unset, data)

        quality_observations = _parse_quality_observations(
            d.pop("quality_observations", UNSET)
        )

        governance_check_response = cls(
            key=key,
            redacted=redacted,
            earned_fraction=earned_fraction,
            reason=reason,
            observed_at=observed_at,
            observed_count=observed_count,
            eligible_count=eligible_count,
            output_port_ids=output_port_ids,
            quality_observations=quality_observations,
        )

        governance_check_response.additional_properties = d
        return governance_check_response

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

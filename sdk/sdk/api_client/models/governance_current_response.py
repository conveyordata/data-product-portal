from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.governance_assessment_response import GovernanceAssessmentResponse


T = TypeVar("T", bound="GovernanceCurrentResponse")


@_attrs_define
class GovernanceCurrentResponse:
    """
    Attributes:
        assessment (GovernanceAssessmentResponse | None):
        stale (bool):
        last_failure_at (datetime.datetime | None):
        interrupted (bool):
    """

    assessment: GovernanceAssessmentResponse | None
    stale: bool
    last_failure_at: datetime.datetime | None
    interrupted: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.governance_assessment_response import (
            GovernanceAssessmentResponse,  # noqa: PLC0415
        )

        assessment: dict[str, Any] | None
        if isinstance(self.assessment, GovernanceAssessmentResponse):
            assessment = self.assessment.to_dict()
        else:
            assessment = self.assessment

        stale = self.stale

        last_failure_at: None | str
        if isinstance(self.last_failure_at, datetime.datetime):
            last_failure_at = self.last_failure_at.isoformat()
        else:
            last_failure_at = self.last_failure_at

        interrupted = self.interrupted

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "assessment": assessment,
                "stale": stale,
                "last_failure_at": last_failure_at,
                "interrupted": interrupted,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.governance_assessment_response import (
            GovernanceAssessmentResponse,  # noqa: PLC0415
        )

        d = dict(src_dict)

        def _parse_assessment(data: object) -> GovernanceAssessmentResponse | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                assessment_type_0 = GovernanceAssessmentResponse.from_dict(data)

                return assessment_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(GovernanceAssessmentResponse | None, data)

        assessment = _parse_assessment(d.pop("assessment"))

        stale = d.pop("stale")

        def _parse_last_failure_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_failure_at_type_0 = datetime.datetime.fromisoformat(data)

                return last_failure_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        last_failure_at = _parse_last_failure_at(d.pop("last_failure_at"))

        interrupted = d.pop("interrupted")

        governance_current_response = cls(
            assessment=assessment,
            stale=stale,
            last_failure_at=last_failure_at,
            interrupted=interrupted,
        )

        governance_current_response.additional_properties = d
        return governance_current_response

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

from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.governance_check_response import GovernanceCheckResponse


T = TypeVar("T", bound="GovernanceAssessmentResponse")


@_attrs_define
class GovernanceAssessmentResponse:
    """
    Attributes:
        evaluated_at (datetime.datetime):
        score (float | None):
        assessment_revision (int):
        checks (list[GovernanceCheckResponse]):
    """

    evaluated_at: datetime.datetime
    score: float | None
    assessment_revision: int
    checks: list[GovernanceCheckResponse]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        evaluated_at = self.evaluated_at.isoformat()

        score: float | None
        score = self.score

        assessment_revision = self.assessment_revision

        checks = []
        for checks_item_data in self.checks:
            checks_item = checks_item_data.to_dict()
            checks.append(checks_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "evaluated_at": evaluated_at,
                "score": score,
                "assessment_revision": assessment_revision,
                "checks": checks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.governance_check_response import (
            GovernanceCheckResponse,  # noqa: PLC0415
        )

        d = dict(src_dict)
        evaluated_at = datetime.datetime.fromisoformat(d.pop("evaluated_at"))

        def _parse_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        score = _parse_score(d.pop("score"))

        assessment_revision = d.pop("assessment_revision")

        checks = []
        _checks = d.pop("checks")
        for checks_item_data in _checks:
            checks_item = GovernanceCheckResponse.from_dict(checks_item_data)

            checks.append(checks_item)

        governance_assessment_response = cls(
            evaluated_at=evaluated_at,
            score=score,
            assessment_revision=assessment_revision,
            checks=checks,
        )

        governance_assessment_response.additional_properties = d
        return governance_assessment_response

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

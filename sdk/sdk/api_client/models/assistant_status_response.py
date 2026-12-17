from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AssistantStatusResponse")


@_attrs_define
class AssistantStatusResponse:
    """
    Attributes:
        configured (bool):
        recipient (None | str):
        consent_given (bool):
        models (list[str] | Unset):
    """

    configured: bool
    recipient: None | str
    consent_given: bool
    models: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        configured = self.configured

        recipient: None | str
        recipient = self.recipient

        consent_given = self.consent_given

        models: list[str] | Unset = UNSET
        if not isinstance(self.models, Unset):
            models = self.models

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "configured": configured,
                "recipient": recipient,
                "consent_given": consent_given,
            }
        )
        if models is not UNSET:
            field_dict["models"] = models

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        configured = d.pop("configured")

        def _parse_recipient(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        recipient = _parse_recipient(d.pop("recipient"))

        consent_given = d.pop("consent_given")

        models = cast(list[str], d.pop("models", UNSET))

        assistant_status_response = cls(
            configured=configured,
            recipient=recipient,
            consent_given=consent_given,
            models=models,
        )

        assistant_status_response.additional_properties = d
        return assistant_status_response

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

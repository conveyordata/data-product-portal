from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.assistant_action import AssistantAction
    from ..models.assistant_link import AssistantLink
    from ..models.assistant_step import AssistantStep


T = TypeVar("T", bound="AskAssistantResponse")


@_attrs_define
class AskAssistantResponse:
    """
    Attributes:
        id (UUID):
        answer (str):
        links (list[AssistantLink]):
        steps (list[AssistantStep] | Unset):
        actions (list[AssistantAction] | Unset):
    """

    id: UUID
    answer: str
    links: list[AssistantLink]
    steps: list[AssistantStep] | Unset = UNSET
    actions: list[AssistantAction] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        answer = self.answer

        links = []
        for links_item_data in self.links:
            links_item = links_item_data.to_dict()
            links.append(links_item)

        steps: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.steps, Unset):
            steps = []
            for steps_item_data in self.steps:
                steps_item = steps_item_data.to_dict()
                steps.append(steps_item)

        actions: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.actions, Unset):
            actions = []
            for actions_item_data in self.actions:
                actions_item = actions_item_data.to_dict()
                actions.append(actions_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "answer": answer,
                "links": links,
            }
        )
        if steps is not UNSET:
            field_dict["steps"] = steps
        if actions is not UNSET:
            field_dict["actions"] = actions

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.assistant_action import AssistantAction  # noqa: PLC0415
        from ..models.assistant_link import AssistantLink  # noqa: PLC0415
        from ..models.assistant_step import AssistantStep  # noqa: PLC0415

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        answer = d.pop("answer")

        links = []
        _links = d.pop("links")
        for links_item_data in _links:
            links_item = AssistantLink.from_dict(links_item_data)

            links.append(links_item)

        _steps = d.pop("steps", UNSET)
        steps: list[AssistantStep] | Unset = UNSET
        if _steps is not UNSET:
            steps = []
            for steps_item_data in _steps:
                steps_item = AssistantStep.from_dict(steps_item_data)

                steps.append(steps_item)

        _actions = d.pop("actions", UNSET)
        actions: list[AssistantAction] | Unset = UNSET
        if _actions is not UNSET:
            actions = []
            for actions_item_data in _actions:
                actions_item = AssistantAction.from_dict(actions_item_data)

                actions.append(actions_item)

        ask_assistant_response = cls(
            id=id,
            answer=answer,
            links=links,
            steps=steps,
            actions=actions,
        )

        ask_assistant_response.additional_properties = d
        return ask_assistant_response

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

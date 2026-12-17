from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.assistant_role import AssistantRole
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.assistant_action import AssistantAction
    from ..models.assistant_link import AssistantLink
    from ..models.assistant_step import AssistantStep


T = TypeVar("T", bound="AssistantChatMessage")


@_attrs_define
class AssistantChatMessage:
    """
    Attributes:
        role (AssistantRole):
        content (str):
        question_id (None | Unset | UUID):
        links (list[AssistantLink] | Unset):
        steps (list[AssistantStep] | Unset):
        actions (list[AssistantAction] | Unset):
    """

    role: AssistantRole
    content: str
    question_id: None | Unset | UUID = UNSET
    links: list[AssistantLink] | Unset = UNSET
    steps: list[AssistantStep] | Unset = UNSET
    actions: list[AssistantAction] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        role = self.role.value

        content = self.content

        question_id: None | str | Unset
        if isinstance(self.question_id, Unset):
            question_id = UNSET
        elif isinstance(self.question_id, UUID):
            question_id = str(self.question_id)
        else:
            question_id = self.question_id

        links: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.links, Unset):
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
                "role": role,
                "content": content,
            }
        )
        if question_id is not UNSET:
            field_dict["question_id"] = question_id
        if links is not UNSET:
            field_dict["links"] = links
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
        role = AssistantRole(d.pop("role"))

        content = d.pop("content")

        def _parse_question_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                question_id_type_0 = UUID(data)

                return question_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        question_id = _parse_question_id(d.pop("question_id", UNSET))

        _links = d.pop("links", UNSET)
        links: list[AssistantLink] | Unset = UNSET
        if _links is not UNSET:
            links = []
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

        assistant_chat_message = cls(
            role=role,
            content=content,
            question_id=question_id,
            links=links,
            steps=steps,
            actions=actions,
        )

        assistant_chat_message.additional_properties = d
        return assistant_chat_message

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

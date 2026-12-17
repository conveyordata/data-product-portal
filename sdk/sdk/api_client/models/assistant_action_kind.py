from enum import StrEnum


class AssistantActionKind(StrEnum):
    ADD_TEAM_MEMBER = "add_team_member"
    CREATE_DATA_PRODUCT = "create_data_product"
    CREATE_OUTPUT_PORT = "create_output_port"
    CREATE_TECHNICAL_ASSET = "create_technical_asset"
    EDIT_DATA_PRODUCT = "edit_data_product"
    EDIT_EXPLORATION = "edit_exploration"
    EDIT_OUTPUT_PORT = "edit_output_port"
    EDIT_TECHNICAL_ASSET = "edit_technical_asset"
    JOIN_TEAM = "join_team"
    LINK_TECHNICAL_ASSET = "link_technical_asset"
    POST_ANNOUNCEMENT = "post_announcement"
    REQUEST_ACCESS = "request_access"
    REVIEW_REQUEST = "review_request"

    def __str__(self) -> str:
        return str(self.value)

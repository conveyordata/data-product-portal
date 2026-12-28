from enum import UNIQUE, Enum, verify

from app.abstract_data_product.type import AbstractDataProductType


@verify(UNIQUE)
class EventEntityType(str, Enum):
    DATA_PRODUCT = "data_product"
    OUTPUT_PORT = "output_port"
    TECHNICAL_ASSET = "technical_asset"
    USER = "user"
    IDENTITY = "identity"
    EXPLORATION = "exploration"
    ANNOUNCEMENT = "announcement"

    @staticmethod
    def for_consumer(
        consumer_type: AbstractDataProductType,
    ) -> "EventEntityType":
        if consumer_type == AbstractDataProductType.EXPLORATION:
            return EventEntityType.EXPLORATION
        return EventEntityType.DATA_PRODUCT


@verify(UNIQUE)
class EventType(str, Enum):
    DATA_OUTPUT_CREATED = "data_output_created"
    DATA_OUTPUT_UPDATED = "data_output_updated"
    DATA_OUTPUT_REMOVED = "data_output_removed"

    DATA_OUTPUT_DATASET_LINK_REQUESTED = "data_output_dataset_link_requested"
    DATA_OUTPUT_DATASET_LINK_APPROVED = "data_output_dataset_link_approved"
    DATA_OUTPUT_DATASET_LINK_DENIED = "data_output_dataset_link_denied"
    DATA_OUTPUT_DATASET_LINK_ADDED = "data_output_dataset_link_added"
    DATA_OUTPUT_DATASET_LINK_REMOVED = "data_output_dataset_link_removed"

    DATA_PRODUCT_CREATED = "data_product_created"
    DATA_PRODUCT_UPDATED = "data_product_updated"
    DATA_PRODUCT_REMOVED = "data_product_removed"
    DATA_PRODUCT_SETTING_UPDATED = "data_product_setting_updated"
    DATA_PRODUCT_ROLE_ASSIGNMENT_CREATED = "data_product_role_assignment_created"
    DATA_PRODUCT_ROLE_ASSIGNMENT_UPDATED = "data_product_role_assignment_updated"
    DATA_PRODUCT_ROLE_ASSIGNMENT_REMOVED = "data_product_role_assignment_removed"
    DATA_PRODUCT_ROLE_ASSIGNMENT_REQUESTED = "data_product_role_assignment_requested"
    DATA_PRODUCT_ROLE_ASSIGNMENT_APPROVED = "data_product_role_assignment_approved"
    DATA_PRODUCT_ROLE_ASSIGNMENT_DENIED = "data_product_role_assignment_denied"

    DATA_PRODUCT_DATASET_LINK_REQUESTED = "data_product_dataset_link_requested"
    DATA_PRODUCT_DATASET_LINK_APPROVED = "data_product_dataset_link_approved"
    DATA_PRODUCT_DATASET_LINK_DENIED = "data_product_dataset_link_denied"
    DATA_PRODUCT_DATASET_LINK_REMOVED = "data_product_dataset_link_removed"
    DATA_PRODUCT_DATASET_LINK_REVOKED = "data_product_dataset_link_revoked"
    DATA_PRODUCT_DATASET_LINK_CANCELLED = "data_product_dataset_link_cancelled"

    DATASET_CREATED = "dataset_created"
    DATASET_UPDATED = "dataset_updated"
    DATASET_REMOVED = "dataset_removed"
    DATASET_SETTING_UPDATED = "dataset_setting_updated"
    DATASET_ROLE_ASSIGNMENT_CREATED = "dataset_role_assignment_created"
    DATASET_ROLE_ASSIGNMENT_UPDATED = "dataset_role_assignment_updated"
    DATASET_ROLE_ASSIGNMENT_REMOVED = "dataset_role_assignment_removed"
    DATASET_ROLE_ASSIGNMENT_REQUESTED = "dataset_role_assignment_requested"
    DATASET_ROLE_ASSIGNMENT_APPROVED = "dataset_role_assignment_approved"
    DATASET_ROLE_ASSIGNMENT_DENIED = "dataset_role_assignment_denied"

    INPUT_PORT_EXPIRING_SOON = "input_port_expiring_soon"

    ANNOUNCEMENT_CREATED = "announcement_created"
    ANNOUNCEMENT_REMOVED = "announcement_removed"

    ADMIN_ACCESS_RECOVERED = "admin_access_recovered"

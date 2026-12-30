from enum import StrEnum


class InputPortConsumerType(StrEnum):
    ABSTRACT_DATA_PRODUCT = "abstract_data_product"
    IDENTITY = "identity"

    def __str__(self) -> str:
        return str(self.value)

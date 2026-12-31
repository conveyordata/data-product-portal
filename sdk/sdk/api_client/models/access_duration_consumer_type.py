from enum import StrEnum


class AccessDurationConsumerType(StrEnum):
    DATA_PRODUCTS = "data_products"
    EXPLORATIONS = "explorations"
    IDENTITIES = "identities"

    def __str__(self) -> str:
        return str(self.value)

from enum import StrEnum


class TechnicalAssetSharing(StrEnum):
    ALL = "all"
    DATA_PRODUCTS_AND_EXPLORATIONS = "data_products_and_explorations"
    IDENTITIES = "identities"
    NONE = "none"

    def __str__(self) -> str:
        return str(self.value)

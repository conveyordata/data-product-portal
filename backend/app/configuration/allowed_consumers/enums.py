from enum import UNIQUE, StrEnum, verify


@verify(UNIQUE)
class AllowedConsumers(StrEnum):
    NONE = "none"
    DATA_PRODUCTS_AND_EXPLORATIONS = "data_products_and_explorations"
    IDENTITIES = "identities"
    ALL = "all"

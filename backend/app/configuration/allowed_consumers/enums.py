from enum import UNIQUE, StrEnum, verify
from typing import Iterable


@verify(UNIQUE)
class AllowedConsumers(StrEnum):
    NONE = "none"
    DATA_PRODUCTS_AND_EXPLORATIONS = "data_products_and_explorations"
    IDENTITIES = "identities"
    ALL = "all"

    @property
    def allows_data_products(self) -> bool:
        return self in (
            AllowedConsumers.ALL,
            AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS,
        )

    @property
    def allows_identities(self) -> bool:
        return self in (AllowedConsumers.ALL, AllowedConsumers.IDENTITIES)

    @classmethod
    def strictest(cls, values: Iterable["AllowedConsumers"]) -> "AllowedConsumers":
        values = list(values)
        data_products = all(
            allowed_consumers.allows_data_products for allowed_consumers in values
        )
        identities = all(
            allowed_consumers.allows_identities for allowed_consumers in values
        )
        if data_products and identities:
            return cls.ALL
        if data_products:
            return cls.DATA_PRODUCTS_AND_EXPLORATIONS
        if identities:
            return cls.IDENTITIES
        return cls.NONE

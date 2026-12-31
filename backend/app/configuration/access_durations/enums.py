from enum import UNIQUE, Enum, verify


@verify(UNIQUE)
class AccessDurationType(str, Enum):
    PERMANENT = "permanent"
    TIME_BOUND = "time_bound"


@verify(UNIQUE)
class AccessDurationConsumerType(str, Enum):
    DATA_PRODUCT = "data_products"
    EXPLORATION = "explorations"
    IDENTITY = "identities"

from enum import UNIQUE, StrEnum, verify


@verify(UNIQUE)
class CheckKey(StrEnum):
    DESCRIPTION = "description"
    PUBLISHED_OUTPUT_PORT = "published_output_port"
    REPORTED_QUALITY = "reported_quality"


@verify(UNIQUE)
class CheckReason(StrEnum):
    INAPPLICABLE = "inapplicable"


@verify(UNIQUE)
class ResourceKind(StrEnum):
    OUTPUT_PORT = "output_port"


@verify(UNIQUE)
class ResourceFinding(StrEnum):
    SCOPE = "scope"

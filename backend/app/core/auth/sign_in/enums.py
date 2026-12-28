from enum import UNIQUE, StrEnum, verify


@verify(UNIQUE)
class IdentitySource(StrEnum):
    USERINFO = "userinfo"
    ACCESS_TOKEN = "access_token"  # noqa: S105
    NO_OIDC = "no_oidc"

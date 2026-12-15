from enum import UNIQUE, IntEnum, verify


@verify(UNIQUE)
class AuthorizationAction(IntEnum):
    """
    The integer values for the authorization actions are stored directly in the DB.
    This means you can change the name of the actions, but not their integer values.
    The values for the actions are spaced on purpose, to make it easier to extend.
    This has no technical benefit, but it makes it easier to read for developers.
    """

    GLOBAL__UPDATE_CONFIGURATION = 101
    # Deprecated: replaced by DATA_PRODUCT__CREATE_OUTPUT_PORT
    GLOBAL__CREATE_OUTPUT_PORT = 103
    GLOBAL__REQUEST_DATAPRODUCT_ACCESS = 104
    GLOBAL__REQUEST_OUTPUT_PORT_ACCESS = 105
    GLOBAL__CREATE_USER = 106
    GLOBAL__DELETE_USER = 107
    GLOBAL__MANAGE_FINALIZERS = 109
    GLOBAL__CREATE_GROUP = 110
    GLOBAL__UPDATE_GROUP = 111
    GLOBAL__DELETE_GROUP = 112
    GLOBAL__CREATE_MACHINE_USER = 113
    GLOBAL__UPDATE_MACHINE_USER = 114
    GLOBAL__DELETE_MACHINE_USER = 115
    GLOBAL__BECOME_ADMIN = 116

    DOMAIN__CREATE_USER = 201
    DOMAIN__UPDATE_USER = 202
    DOMAIN__DELETE_USER = 203
    DOMAIN__CREATE_DATA_PRODUCT = 102
    DOMAIN__CREATE_EXPLORATION = 108

    DATA_PRODUCT__UPDATE_PROPERTIES = 301
    DATA_PRODUCT__UPDATE_SETTINGS = 302
    DATA_PRODUCT__UPDATE_STATUS = 303
    DATA_PRODUCT__DELETE = 304
    DATA_PRODUCT__CREATE_USER = 305
    DATA_PRODUCT__UPDATE_USER = 306
    DATA_PRODUCT__DELETE_USER = 307
    DATA_PRODUCT__APPROVE_USER_REQUEST = 308
    DATA_PRODUCT__CREATE_TECHNICAL_ASSET = 309
    DATA_PRODUCT__UPDATE_TECHNICAL_ASSET = 310
    DATA_PRODUCT__DELETE_TECHNICAL_ASSET = 311
    DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK = 312
    DATA_PRODUCT__REQUEST_OUTPUT_PORT_ACCESS = 313
    DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS = 314
    DATA_PRODUCT__READ_INTEGRATIONS = 315
    DATA_PRODUCT__CREATE_OUTPUT_PORT = 316

    OUTPUT_PORT__UPDATE_PROPERTIES = 401
    OUTPUT_PORT__UPDATE_SETTINGS = 402
    OUTPUT_PORT__UPDATE_STATUS = 403
    OUTPUT_PORT__DELETE = 404
    OUTPUT_PORT__CREATE_USER = 405
    OUTPUT_PORT__UPDATE_USER = 406
    OUTPUT_PORT__DELETE_USER = 407
    OUTPUT_PORT__APPROVE_USER_REQUEST = 408
    # Deprecated: Technical Asset links no longer need approval
    OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST = 409
    OUTPUT_PORT__REVOKE_TECHNICAL_ASSET_LINK = 410
    OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST = 411
    OUTPUT_PORT__REVOKE_DATAPRODUCT_ACCESS = 412
    OUTPUT_PORT__READ_INTEGRATIONS = 413
    OUTPUT_PORT__UPDATE_DATA_QUALITY = 414
    OUTPUT_PORT__UPDATE_CONTRACT = 415
    OUTPUT_PORT__UPDATE_QUERY_STATS = 416

    # The hidden section contains actions that can't be modified by Portal admins. They are used to ensure hidden
    # Data Products or private Output Ports are not accessible by default to any user, and can only be accessed by users with the right permissions.
    # Discoverable Data Products or public, restricted Output Ports ensure that everyone has this permission on their Data Product without any role.
    HIDDEN__DATA_PRODUCT__READ = 901
    HIDDEN__OUTPUT_PORT__READ = 902

    @property
    def targets_domain(self) -> bool:
        return self._targets("DOMAIN")

    @property
    def targets_data_product(self) -> bool:
        return self._targets("DATA_PRODUCT")

    @property
    def targets_output_port(self) -> bool:
        return self._targets("OUTPUT_PORT")

    def _targets(self, resource: str) -> bool:
        return self.name.removeprefix("HIDDEN__").startswith(f"{resource}__")

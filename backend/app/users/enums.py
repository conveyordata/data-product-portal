from enum import Enum


class RequestTypes(str, Enum):
    InputPort = "InputPort"
    DataProductRoleAssignment = "DataProductRoleAssignment"

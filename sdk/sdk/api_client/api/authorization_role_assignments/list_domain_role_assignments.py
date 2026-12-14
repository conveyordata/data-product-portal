from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.list_domain_role_assignments_response import (
    ListDomainRoleAssignmentsResponse,
)
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    domain_id: UUID | Unset = UNSET,
    identity_id: UUID | Unset = UNSET,
    role_id: UUID | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    json_domain_id: str | Unset = UNSET
    if not isinstance(domain_id, Unset):
        json_domain_id = str(domain_id)
    params["domain_id"] = json_domain_id

    json_identity_id: str | Unset = UNSET
    if not isinstance(identity_id, Unset):
        json_identity_id = str(identity_id)
    params["identity_id"] = json_identity_id

    json_role_id: str | Unset = UNSET
    if not isinstance(role_id, Unset):
        json_role_id = str(role_id)
    params["role_id"] = json_role_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v2/authz/role_assignments/domain",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> HTTPValidationError | ListDomainRoleAssignmentsResponse | None:
    if response.status_code == 200:
        response_200 = ListDomainRoleAssignmentsResponse.from_dict(response.json())

        return response_200

    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[HTTPValidationError | ListDomainRoleAssignmentsResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    domain_id: UUID | Unset = UNSET,
    identity_id: UUID | Unset = UNSET,
    role_id: UUID | Unset = UNSET,
) -> Response[HTTPValidationError | ListDomainRoleAssignmentsResponse]:
    """List Domain Role Assignments

    Args:
        domain_id (UUID | Unset):
        identity_id (UUID | Unset):
        role_id (UUID | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[HTTPValidationError | ListDomainRoleAssignmentsResponse]
    """

    kwargs = _get_kwargs(
        domain_id=domain_id,
        identity_id=identity_id,
        role_id=role_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    domain_id: UUID | Unset = UNSET,
    identity_id: UUID | Unset = UNSET,
    role_id: UUID | Unset = UNSET,
) -> HTTPValidationError | ListDomainRoleAssignmentsResponse | None:
    """List Domain Role Assignments

    Args:
        domain_id (UUID | Unset):
        identity_id (UUID | Unset):
        role_id (UUID | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        HTTPValidationError | ListDomainRoleAssignmentsResponse
    """

    return sync_detailed(
        client=client,
        domain_id=domain_id,
        identity_id=identity_id,
        role_id=role_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    domain_id: UUID | Unset = UNSET,
    identity_id: UUID | Unset = UNSET,
    role_id: UUID | Unset = UNSET,
) -> Response[HTTPValidationError | ListDomainRoleAssignmentsResponse]:
    """List Domain Role Assignments

    Args:
        domain_id (UUID | Unset):
        identity_id (UUID | Unset):
        role_id (UUID | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[HTTPValidationError | ListDomainRoleAssignmentsResponse]
    """

    kwargs = _get_kwargs(
        domain_id=domain_id,
        identity_id=identity_id,
        role_id=role_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    domain_id: UUID | Unset = UNSET,
    identity_id: UUID | Unset = UNSET,
    role_id: UUID | Unset = UNSET,
) -> HTTPValidationError | ListDomainRoleAssignmentsResponse | None:
    """List Domain Role Assignments

    Args:
        domain_id (UUID | Unset):
        identity_id (UUID | Unset):
        role_id (UUID | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        HTTPValidationError | ListDomainRoleAssignmentsResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            domain_id=domain_id,
            identity_id=identity_id,
            role_id=role_id,
        )
    ).parsed

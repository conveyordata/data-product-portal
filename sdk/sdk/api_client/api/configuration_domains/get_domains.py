from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.authorization_action import AuthorizationAction
from ...models.get_domains_response import GetDomainsResponse
from ...models.http_validation_error import HTTPValidationError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    action: AuthorizationAction | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    json_action: int | Unset = UNSET
    if not isinstance(action, Unset):
        json_action = action.value

    params["action"] = json_action

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v2/configuration/domains",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> GetDomainsResponse | HTTPValidationError | None:
    if response.status_code == 200:
        response_200 = GetDomainsResponse.from_dict(response.json())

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
) -> Response[GetDomainsResponse | HTTPValidationError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    action: AuthorizationAction | Unset = UNSET,
) -> Response[GetDomainsResponse | HTTPValidationError]:
    """Get Domains

    Args:
        action (AuthorizationAction | Unset): The integer values for the authorization actions are
            stored directly in the DB.
            This means you can change the name of the actions, but not their integer values.
            The values for the actions are spaced on purpose, to make it easier to extend.
            This has no technical benefit, but it makes it easier to read for developers.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetDomainsResponse | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        action=action,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    action: AuthorizationAction | Unset = UNSET,
) -> GetDomainsResponse | HTTPValidationError | None:
    """Get Domains

    Args:
        action (AuthorizationAction | Unset): The integer values for the authorization actions are
            stored directly in the DB.
            This means you can change the name of the actions, but not their integer values.
            The values for the actions are spaced on purpose, to make it easier to extend.
            This has no technical benefit, but it makes it easier to read for developers.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetDomainsResponse | HTTPValidationError
    """

    return sync_detailed(
        client=client,
        action=action,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    action: AuthorizationAction | Unset = UNSET,
) -> Response[GetDomainsResponse | HTTPValidationError]:
    """Get Domains

    Args:
        action (AuthorizationAction | Unset): The integer values for the authorization actions are
            stored directly in the DB.
            This means you can change the name of the actions, but not their integer values.
            The values for the actions are spaced on purpose, to make it easier to extend.
            This has no technical benefit, but it makes it easier to read for developers.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetDomainsResponse | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        action=action,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    action: AuthorizationAction | Unset = UNSET,
) -> GetDomainsResponse | HTTPValidationError | None:
    """Get Domains

    Args:
        action (AuthorizationAction | Unset): The integer values for the authorization actions are
            stored directly in the DB.
            This means you can change the name of the actions, but not their integer values.
            The values for the actions are spaced on purpose, to make it easier to extend.
            This has no technical benefit, but it makes it easier to read for developers.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetDomainsResponse | HTTPValidationError
    """

    return (
        await asyncio_detailed(
            client=client,
            action=action,
        )
    ).parsed

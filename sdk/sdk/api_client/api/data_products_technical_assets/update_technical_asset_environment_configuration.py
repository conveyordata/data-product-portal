from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.invalid_environment_configuration_response import (
    InvalidEnvironmentConfigurationResponse,
)
from ...models.technical_asset_environment_configuration_update import (
    TechnicalAssetEnvironmentConfigurationUpdate,
)
from ...models.update_technical_asset_response import UpdateTechnicalAssetResponse
from ...types import Response


def _get_kwargs(
    data_product_id: UUID,
    id: UUID,
    *,
    body: TechnicalAssetEnvironmentConfigurationUpdate,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/api/v2/data_products/{data_product_id}/technical_assets/{id}/environment_configuration".format(
            data_product_id=quote(str(data_product_id), safe=""),
            id=quote(str(id), safe=""),
        ),
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> (
    Any
    | HTTPValidationError
    | InvalidEnvironmentConfigurationResponse
    | UpdateTechnicalAssetResponse
    | None
):
    if response.status_code == 200:
        response_200 = UpdateTechnicalAssetResponse.from_dict(response.json())

        return response_200

    if response.status_code == 400:
        response_400 = InvalidEnvironmentConfigurationResponse.from_dict(
            response.json()
        )

        return response_400

    if response.status_code == 404:
        response_404 = cast(Any, None)
        return response_404

    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[
    Any
    | HTTPValidationError
    | InvalidEnvironmentConfigurationResponse
    | UpdateTechnicalAssetResponse
]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    data_product_id: UUID,
    id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: TechnicalAssetEnvironmentConfigurationUpdate,
) -> Response[
    Any
    | HTTPValidationError
    | InvalidEnvironmentConfigurationResponse
    | UpdateTechnicalAssetResponse
]:
    """Update Technical Asset Environment Configuration

    Args:
        data_product_id (UUID):
        id (UUID):
        body (TechnicalAssetEnvironmentConfigurationUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | HTTPValidationError | InvalidEnvironmentConfigurationResponse | UpdateTechnicalAssetResponse]
    """

    kwargs = _get_kwargs(
        data_product_id=data_product_id,
        id=id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    data_product_id: UUID,
    id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: TechnicalAssetEnvironmentConfigurationUpdate,
) -> (
    Any
    | HTTPValidationError
    | InvalidEnvironmentConfigurationResponse
    | UpdateTechnicalAssetResponse
    | None
):
    """Update Technical Asset Environment Configuration

    Args:
        data_product_id (UUID):
        id (UUID):
        body (TechnicalAssetEnvironmentConfigurationUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | HTTPValidationError | InvalidEnvironmentConfigurationResponse | UpdateTechnicalAssetResponse
    """

    return sync_detailed(
        data_product_id=data_product_id,
        id=id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    data_product_id: UUID,
    id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: TechnicalAssetEnvironmentConfigurationUpdate,
) -> Response[
    Any
    | HTTPValidationError
    | InvalidEnvironmentConfigurationResponse
    | UpdateTechnicalAssetResponse
]:
    """Update Technical Asset Environment Configuration

    Args:
        data_product_id (UUID):
        id (UUID):
        body (TechnicalAssetEnvironmentConfigurationUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | HTTPValidationError | InvalidEnvironmentConfigurationResponse | UpdateTechnicalAssetResponse]
    """

    kwargs = _get_kwargs(
        data_product_id=data_product_id,
        id=id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    data_product_id: UUID,
    id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: TechnicalAssetEnvironmentConfigurationUpdate,
) -> (
    Any
    | HTTPValidationError
    | InvalidEnvironmentConfigurationResponse
    | UpdateTechnicalAssetResponse
    | None
):
    """Update Technical Asset Environment Configuration

    Args:
        data_product_id (UUID):
        id (UUID):
        body (TechnicalAssetEnvironmentConfigurationUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | HTTPValidationError | InvalidEnvironmentConfigurationResponse | UpdateTechnicalAssetResponse
    """

    return (
        await asyncio_detailed(
            data_product_id=data_product_id,
            id=id,
            client=client,
            body=body,
        )
    ).parsed

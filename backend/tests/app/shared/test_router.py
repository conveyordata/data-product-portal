from typing import Annotated

import pytest
from fastapi import Body, File, Form, Query, params
from fastapi.dependencies.models import Dependant
from fastapi.dependencies.utils import is_scalar_field
from fastapi.routing import APIRoute
from pydantic import AliasChoices, BaseModel, Field

from app.core.authz.authorization import Enforcement
from app.core.authz.resolvers import EmptyResolver, resolver_for
from app.database.database import get_system_db_session
from app.database.deps import get_db_session
from app.main import app
from app.open_api_export import custom_openapi
from tests.route_util import iter_app_routes


def test_routes__return_object_or_none():
    """
    Scans all FastAPI application routes via the OpenAPI spec to ensure no endpoint
    returns a primitive or array type at the top level.
    Only Objects (Pydantic Models) or None are allowed.
    """
    openapi_schema = custom_openapi(app)
    invalid_endpoints = []

    primitive_types = {"string", "integer", "number", "boolean", "null"}

    for path, path_item in openapi_schema.get("paths", {}).items():
        for method, operation in path_item.items():
            for response in operation.get("responses", {}).values():
                for media_type_obj in response.get("content", {}).values():
                    schema = media_type_obj.get("schema")
                    if not isinstance(schema, dict):
                        continue

                    schema_type = schema.get("type")
                    if schema_type == "array" or schema_type in primitive_types:
                        invalid_endpoints.append(
                            f"Route '{method.upper()} {path}' returns forbidden top-level schema type: {schema_type}."
                        )

    error_msg = "The following endpoints return forbidden top-level types (must be Object or None):\n"
    error_msg += "\n".join(invalid_endpoints)

    assert not invalid_endpoints, error_msg


def test_schemas__use_no_old_names():
    """
    Scans all FastAPI application routes via the OpenAPI spec to ensure that no
    key in the request or response body contains 'dataset' or 'data_output'.
    """
    openapi_schema = app.openapi()
    paths = openapi_schema.get("paths", {})
    schemas = openapi_schema.get("components", {}).get("schemas", {})

    invalid_keys = []
    old_names = ["data_output", "dataset"]
    visited_schemas = set()

    def check_schema(schema_dict: dict, context: str):
        if not isinstance(schema_dict, dict):
            return

        if "$ref" in schema_dict:
            ref_name = schema_dict["$ref"].split("/")[-1]
            if ref_name in visited_schemas:
                return
            visited_schemas.add(ref_name)
            schema_dict = schemas.get(ref_name, {})

        properties = schema_dict.get("properties", {})
        for prop_name, prop_val in properties.items():
            if any(old_name in prop_name.lower() for old_name in old_names):
                invalid_keys.append(f"{context} -> field '{prop_name}'")

            check_schema(prop_val, f"{context}.{prop_name}")

        if schema_dict.get("type") == "array" and "items" in schema_dict:
            check_schema(schema_dict["items"], context)

        for combiner in ["anyOf", "allOf", "oneOf"]:
            if combiner in schema_dict:
                for sub_schema in schema_dict[combiner]:
                    check_schema(sub_schema, context)

    for path, path_item in paths.items():
        if not path.startswith("/api/v2/"):
            continue

        for method, operation in path_item.items():
            if method.lower() not in ["get", "post", "put", "delete", "patch"]:
                continue

            context_prefix = f"Route '{method.upper()} {path}'"

            request_body = operation.get("requestBody", {})
            content = request_body.get("content", {})
            for media_type_obj in content.values():
                if "schema" in media_type_obj:
                    check_schema(
                        media_type_obj["schema"], f"{context_prefix} [Request Body]"
                    )

            responses = operation.get("responses", {})
            for status_code, response_obj in responses.items():
                resp_content = response_obj.get("content", {})
                for media_type_obj in resp_content.values():
                    if "schema" in media_type_obj:
                        check_schema(
                            media_type_obj["schema"],
                            f"{context_prefix} [Response {status_code}]",
                        )

    error_msg = "The following routes contain 'dataset' or 'data_output' in request or response keys:\n"
    error_msg += "\n".join(invalid_keys)

    assert not invalid_keys, error_msg


def test_routes__use_no_old_names_in_url():
    """
    Scans all FastAPI application routes to ensure that no key in the request
    or response body contains the key 'dataset' or `data_output`
    """

    old_names = ["data_output", "dataset"]

    def route_path_contains_old_name(path: str):
        return any(old_name in path.lower() for old_name in old_names)

    paths = app.openapi().get("paths", {})
    invalid_routes = [
        path
        for path in paths
        if path.startswith("/api/v2/") and route_path_contains_old_name(path)
    ]

    error_msg = "The following routes contain 'dataset' or 'data_output' in the URL:\n"
    error_msg += "\n".join(invalid_routes)

    assert not invalid_routes, error_msg


def test_routes__take_no_token_param():
    def get_all_query_param_names(dependant: Dependant) -> set:
        param_names = {param.name for param in dependant.query_params}
        for sub_dependant in dependant.dependencies:
            param_names.update(get_all_query_param_names(sub_dependant))
        return param_names

    routes_with_token = [
        f"{route.path} [{route.name}]"
        for route in app.routes
        if isinstance(route, APIRoute)
        and "token" in get_all_query_param_names(route.dependant)
    ]

    assert not routes_with_token, (
        f"Found unwanted 'token' query parameter in the following routes: {routes_with_token}"
    )


def test_openapi__operation_ids_are_unique():
    openapi_schema = app.openapi()
    operation_ids = set()
    duplicates = set()

    for methods in openapi_schema.get("paths", {}).values():
        for config in methods.values():
            if operation_id := config.get("operationId"):
                if operation_id in operation_ids:
                    duplicates.add(operation_id)
                operation_ids.add(operation_id)

    assert not duplicates, f"Duplicate operationIds found in OpenAPI spec: {duplicates}"


def test_openapi__file_upload_uses_binary_schema():
    path = (
        "/api/v2/data_products/{data_product_id}/output_ports/{id}/data_contract/upload"
    )
    schema = custom_openapi(app)["paths"][path]["post"]["requestBody"]["content"][
        "multipart/form-data"
    ]["schema"]["properties"]["file"]

    assert schema == {
        "type": "string",
        "format": "binary",
        "title": "File",
    }


def _enforcements(route) -> list[Enforcement]:
    return [
        d.call for d in route.dependant.dependencies if isinstance(d.call, Enforcement)
    ]


def _route_has_authorization_enforce(route) -> bool:
    return bool(_enforcements(route))


def test_routes__declare_at_most_one_enforcement():
    offenders = [
        f"{route.path} [{route.name}]"
        for route in iter_app_routes()
        if len(_enforcements(route)) > 1
    ]
    assert not offenders, "Combine checks with Authorization.all_of:\n" + "\n".join(
        offenders
    )


def _iter_dependants(dependant: Dependant):
    yield dependant
    for dependency in dependant.dependencies:
        yield from _iter_dependants(dependency)


def test_routes__protected_v2_route_enforces_authorization():
    excluded_paths = {
        # Everyone is allowed to read the list of data products, so no authorization is needed.
        # We filter out hidden data products in the service layer
        "/api/v2/data_products",
    }
    missing = []

    for route in iter_app_routes():
        if not getattr(route, "path", "").startswith("/api/v2/"):
            continue
        # We only check data products paths
        if not route.path.startswith("/api/v2/data_products"):
            continue
        if route.path in excluded_paths:
            continue

        if not _route_has_authorization_enforce(route):
            missing.append(f"{route.path} [{route.name}]")

    assert not missing, (
        "The following API routes do not declare an Authorization.enforce dependency:\n"
        + "\n".join(missing)
    )


def test_routes__db_session_dependencies_use_function_scope():
    invalid = []

    for route in iter_app_routes():
        for dependant in _iter_dependants(route.dependant):
            call = getattr(dependant, "call", None)
            if call not in {get_db_session, get_system_db_session}:
                continue
            if getattr(dependant, "scope", None) != "function":
                invalid.append(
                    f"{route.path} [{route.name}] uses {call.__name__} without scope='function'"
                )

    assert not invalid, (
        "The following API routes use database session dependencies without "
        "scope='function':\n" + "\n".join(invalid)
    )


def test_routes__only_use_get_db_session():
    exceptions = [
        # Device flow routs don't need an authenticated session, since the user is unauthenticated at this point.
        "/api/v2/authn/device/device_token",
        "/api/v2/authn/device/jwt_token",
        "/api/v2/authn/device",
        "/api/v2/authn/device/deny",
        "/api/v2/authn/device/allow",
        "/api/v2/authn/device/callback",
    ]

    invalid = []

    for route in iter_app_routes():
        if route.path in exceptions:
            continue
        direct_calls = {
            getattr(dependant, "call", None)
            for dependant in getattr(route.dependant, "dependencies", []) or []
        }

        if get_system_db_session in direct_calls:
            invalid.append(
                f"{route.path} [{route.name}] uses get_system_db_session directly"
            )

    assert not invalid, (
        "The following API routes use get_system_db_session directly instead of "
        "get_db_session:\n" + "\n".join(invalid)
    )


def test_routes__not_v2_are_deprecated():
    """
    Ensures that all routes not starting with /api/v2/ are marked as deprecated.
    """
    # Add paths or route names here to skip this check
    EXCEPTIONS = {
        "/mcp",
    }

    non_deprecated_old_routes = []

    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue

        # Skip exceptions
        if route.path in EXCEPTIONS or route.name in EXCEPTIONS:
            continue

        if not route.path.startswith("/api/v2/") and not route.deprecated:
            non_deprecated_old_routes.append(
                f"Route '{route.name}' ('{route.path}') is not /api/v2/ but is NOT marked as deprecated."
            )

    error_msg = (
        "The following routes are legacy (not /api/v2/) but lack the 'deprecated=True' flag:\n"
        + "\n".join(non_deprecated_old_routes)
    )

    assert not non_deprecated_old_routes, error_msg


class _DataProductPayload(BaseModel):
    data_product_id: str


class _AliasedDataProductPayload(BaseModel):
    data_product_id: str = Field(validation_alias=AliasChoices("dp", "data_product_id"))


def _no_key_endpoint(): ...


def _aliased_query_endpoint(data_product_id: Annotated[str, Query(alias="dp")]): ...


def _aliased_body_endpoint(payload: _AliasedDataProductPayload): ...


def _form_body_endpoint(payload: Annotated[_DataProductPayload, Form()]): ...


def _file_body_endpoint(data_product_id: Annotated[bytes, File()]): ...


def _list_query_endpoint(data_product_id: Annotated[list[str], Query()]): ...


def _scalar_body_endpoint(data_product_id: Annotated[str, Body()]): ...


def _embedded_body_endpoint(
    data_product_id: Annotated[str, Body()], other: Annotated[str, Body()]
): ...


def _is_supported_key(dependant: Dependant, key: str) -> bool:
    if any(p.name == key for p in dependant.path_params):
        return True
    if any(
        p.name == key and p.alias == key and is_scalar_field(p)
        for p in dependant.query_params
    ):
        return True
    if len(dependant.body_params) != 1:
        return False
    body = dependant.body_params[0].field_info
    if type(body) is not params.Body or body.embed:
        return False
    field = getattr(body.annotation, "model_fields", {}).get(key)
    return field is not None and field.alias is None and field.validation_alias is None


@pytest.mark.parametrize(
    "endpoint",
    [
        _no_key_endpoint,
        _aliased_query_endpoint,
        _aliased_body_endpoint,
        _form_body_endpoint,
        _file_body_endpoint,
        _list_query_endpoint,
        _scalar_body_endpoint,
        _embedded_body_endpoint,
    ],
)
def test_is_supported_key__rejects_unsupported_shape(endpoint):
    assert not _is_supported_key(APIRoute("/x", endpoint).dependant, "data_product_id")


def _enforced_routes():
    for route in iter_app_routes():
        for enforcement in _enforcements(route):
            for check in enforcement.checks():
                if check.resolver is not EmptyResolver:
                    yield pytest.param(
                        getattr(route, "original_route", route).dependant,
                        check.object_id,
                        id=f"{','.join(sorted(route.methods))} {route.path} {check.action.name}",
                    )


def test_enforce__routes_discovered():
    assert list(_enforced_routes())


@pytest.mark.parametrize(("dependant", "key"), _enforced_routes())
def test_enforce__object_id_resolvable_on_route(dependant: Dependant, key: str):
    assert _is_supported_key(dependant, key), (
        f"'{key}' is not declared in a supported shape, "
        "see 'Resolving the object' in backend/app/core/authz/README.md"
    )


def test_enforce__resolver_matches_the_one_check_access_uses():
    offenders = [
        f"{','.join(sorted(route.methods))} {route.path} {check.action.name}: "
        f"{check.resolver.__name__} is no {resolver_for(check.action).__name__}"
        for route in iter_app_routes()
        for enforcement in _enforcements(route)
        for check in enforcement.checks()
        if not issubclass(check.resolver, resolver_for(check.action))
    ]
    assert not offenders, offenders

import asyncio
import json
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.authz import Action
from app.core.authz.resolvers import (
    AuthorizationContext,
    DataProductResolver,
    DomainResolver,
    EmptyResolver,
    OutputPortResolver,
    SubjectResolver,
    resolver_for,
)
from tests.factories import OutputPortFactory
from tests.session_util import recorded_selects


class _DataProductPayload(BaseModel):
    data_product_id: str


def _query_or_path_endpoint(data_product_id: str): ...


def _model_body_endpoint(payload: _DataProductPayload): ...


def _no_key_endpoint(): ...


def _request(endpoint, path="/x", path_params=None, query="", body=b"") -> Request:
    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/",
        "headers": [],
        "query_string": query.encode(),
        "path_params": path_params or {},
        "route": APIRoute(path, endpoint),
    }
    return Request(scope, receive)


def _json(**values) -> bytes:
    return json.dumps(values).encode()


_TARGET = uuid4()
_OTHER = uuid4()


@pytest.mark.parametrize(
    ("http_request", "expected"),
    [
        pytest.param(
            _request(
                _query_or_path_endpoint,
                "/x/{data_product_id}",
                {"data_product_id": str(_TARGET)},
                f"data_product_id={_OTHER}",
                _json(data_product_id=str(_OTHER)),
            ),
            _TARGET,
            id="path ignores query and body",
        ),
        pytest.param(
            _request(
                _query_or_path_endpoint,
                query=f"data_product_id={_TARGET}",
                body=_json(data_product_id=str(_OTHER)),
            ),
            _TARGET,
            id="query ignores body",
        ),
        pytest.param(
            _request(
                _model_body_endpoint,
                query=f"data_product_id={_OTHER}",
                body=_json(data_product_id=str(_TARGET)),
            ),
            _TARGET,
            id="body ignores query",
        ),
        pytest.param(
            _request(
                _model_body_endpoint,
                "/x/{data_product_id}",
                {"data_product_id": str(_OTHER)},
                body=_json(data_product_id=str(_TARGET)),
            ),
            _TARGET,
            id="body ignores undeclared path placeholder",
        ),
        pytest.param(
            _request(_model_body_endpoint, body=b"data_product_id=x"),
            None,
            id="non-json body",
        ),
        pytest.param(
            _request(_model_body_endpoint, body=_json(data_product_id=None)),
            None,
            id="json null",
        ),
        pytest.param(
            _request(
                _no_key_endpoint,
                query=f"data_product_id={_OTHER}",
                body=_json(data_product_id=str(_OTHER)),
            ),
            None,
            id="undeclared key",
        ),
    ],
)
def test_resolve_id__reads_only_declared_location(http_request: Request, expected):
    resolved = asyncio.run(
        DataProductResolver.resolve_id(http_request, "data_product_id", None)
    )
    assert resolved == expected


_ID = uuid4()


@pytest.mark.parametrize("value", [str(_ID).upper(), _ID.hex], ids=["upper", "hex"])
def test_resolve_id__accepts_any_uuid_spelling(value):
    http_request = _request(
        _query_or_path_endpoint, "/x/{data_product_id}", {"data_product_id": value}
    )
    resolved = asyncio.run(
        SubjectResolver.resolve_id(http_request, "data_product_id", None)
    )
    assert resolved == _ID


class _UuidPayload(BaseModel):
    data_product_id: UUID


def _uuid_path_or_query_endpoint(data_product_id: UUID): ...


def _uuid_body_endpoint(payload: _UuidPayload): ...


@pytest.mark.parametrize(
    ("endpoint", "path", "path_params", "query", "body"),
    [
        pytest.param(
            _uuid_path_or_query_endpoint,
            "/x/{data_product_id}",
            {"data_product_id": "not-a-uuid"},
            "",
            None,
            id="path",
        ),
        pytest.param(
            _uuid_path_or_query_endpoint,
            "/x/{data_product_id}",
            {"data_product_id": "*"},
            "",
            None,
            id="wildcard",
        ),
        pytest.param(
            _uuid_path_or_query_endpoint,
            "/x",
            None,
            "data_product_id=not-a-uuid",
            None,
            id="query",
        ),
        pytest.param(
            _uuid_body_endpoint,
            "/x",
            None,
            "",
            {"data_product_id": "not-a-uuid"},
            id="body",
        ),
        pytest.param(
            _uuid_body_endpoint,
            "/x",
            None,
            "",
            {"data_product_id": ["allowed"]},
            id="non-string body value",
        ),
    ],
)
def test_resolve_id__rejects_a_malformed_id_like_fastapi(
    endpoint, path, path_params, query, body
):
    app = FastAPI()
    app.add_api_route(path, endpoint, methods=["POST"])
    url = path.format(**(path_params or {})) + (f"?{query}" if query else "")
    expected = TestClient(app).post(url, json=body).json()["detail"]
    http_request = _request(
        endpoint,
        path,
        path_params,
        query,
        b"" if body is None else json.dumps(body).encode(),
    )

    with pytest.raises(RequestValidationError) as rejected:
        asyncio.run(SubjectResolver.resolve_id(http_request, "data_product_id", None))

    assert jsonable_encoder(rejected.value.errors()) == expected


def test_context__output_port_reads_parent_and_domain_in_one_query(session):
    output_port = OutputPortFactory()
    expected = AuthorizationContext(
        object_id=str(output_port.id),
        parent_id=str(output_port.data_product_id),
        domain_id=str(output_port.data_product.domain_id),
    )

    with recorded_selects() as queries:
        context = OutputPortResolver.context(session, output_port.id)

    assert context == expected
    assert len(queries) == 1


@pytest.mark.parametrize(
    ("id_", "object_id"), [(None, "*"), (_ID, str(_ID))], ids=["none", "unknown"]
)
def test_context__output_port_wildcards_when_no_output_port(session, id_, object_id):
    assert OutputPortResolver.context(session, id_) == AuthorizationContext(
        object_id=object_id, parent_id="*", domain_id="*"
    )


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (Action.DOMAIN__CREATE_USER, DomainResolver),
        (Action.DATA_PRODUCT__UPDATE_PROPERTIES, DataProductResolver),
        (Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver),
        (Action.OUTPUT_PORT__UPDATE_PROPERTIES, OutputPortResolver),
        (Action.HIDDEN__OUTPUT_PORT__READ, OutputPortResolver),
        (Action.GLOBAL__CREATE_OUTPUT_PORT, EmptyResolver),
    ],
)
def test_resolver_for__picks_the_resolver_of_the_targeted_resource(action, expected):
    assert resolver_for(action) is expected

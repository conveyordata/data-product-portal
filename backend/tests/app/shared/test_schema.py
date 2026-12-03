from datetime import datetime, timedelta, timezone
from inspect import isclass
from typing import Annotated, Any, Iterator, TypeAliasType, get_args, get_origin

from fastapi.dependencies.models import Dependant
from pydantic import (
    AwareDatetime,
    BaseModel,
    FutureDatetime,
    NaiveDatetime,
    PastDatetime,
    TypeAdapter,
)
from pydantic.fields import FieldInfo

from app.authorization.roles.schema import Scope
from app.shared.schema import UTC_SERIALIZER, ApiDateTime
from tests.factories import GlobalRoleAssignmentFactory, RoleFactory, UserFactory
from tests.route_util import iter_app_routes

PYDANTIC_DATETIMES = {AwareDatetime, FutureDatetime, NaiveDatetime, PastDatetime}


def test_api_datetime__sent_as_utc_with_timezone(client):
    user = UserFactory()
    GlobalRoleAssignmentFactory(
        identity_id=user.id,
        role_id=RoleFactory(scope=Scope.GLOBAL).id,
        requested_on=datetime(2026, 12, 2, 10, 30),
    )

    response = client.get(
        "/api/v2/authz/role_assignments/global", params={"identity_id": str(user.id)}
    )

    assert response.status_code == 200, response.text
    assignment = response.json()["role_assignments"][0]
    assert assignment["requested_on"] == "2026-12-02T10:30:00Z"


def test_api_datetime__other_timezone_converted_to_utc():
    value = datetime(2026, 12, 2, 11, 30, tzinfo=timezone(timedelta(hours=1)))

    assert TypeAdapter(ApiDateTime).dump_json(value) == b'"2026-12-02T10:30:00Z"'


def test_api_datetime__used_by_every_route_field():
    offenders: set[str] = set()
    seen: set[type] = set()
    routes = [r for r in iter_app_routes() if hasattr(r, "dependant")]
    assert routes
    for route in routes:
        offenders |= set(
            _bare_datetimes(getattr(route, "response_model", None), route.path, seen)
        )
        for dependant in _iter_dependants(route.dependant):
            for param in [
                *dependant.path_params,
                *dependant.query_params,
                *dependant.header_params,
                *dependant.body_params,
            ]:
                offenders |= set(
                    _field_bare_datetimes(
                        param.field_info, f"{route.path} {param.name}", seen
                    )
                )

    assert not offenders, "Use ApiDateTime instead of datetime:\n" + "\n".join(
        sorted(offenders)
    )


def _iter_dependants(dependant: Dependant) -> Iterator[Dependant]:
    yield dependant
    for dependency in dependant.dependencies:
        yield from _iter_dependants(dependency)


def _field_bare_datetimes(
    field: FieldInfo, where: str, seen: set[type]
) -> Iterator[str]:
    if _is_datetime(field.annotation):
        if UTC_SERIALIZER not in field.metadata:
            yield where
        return
    yield from _bare_datetimes(field.annotation, where, seen)


def _bare_datetimes(annotation: Any, where: str, seen: set[type]) -> Iterator[str]:
    if _is_datetime(annotation):
        yield where
    elif get_origin(annotation) is Annotated:
        base, *metadata = get_args(annotation)
        if base is not datetime or UTC_SERIALIZER not in metadata:
            yield from _bare_datetimes(base, where, seen)
    elif isinstance(annotation, TypeAliasType):
        yield from _bare_datetimes(annotation.__value__, where, seen)
    elif isclass(annotation) and issubclass(annotation, BaseModel):
        if annotation in seen:
            return
        seen.add(annotation)
        for name, field in annotation.model_fields.items():
            yield from _field_bare_datetimes(
                field, f"{annotation.__module__}.{annotation.__qualname__}.{name}", seen
            )
    else:
        for arg in get_args(annotation):
            yield from _bare_datetimes(arg, where, seen)


def _is_datetime(annotation: Any) -> bool:
    return annotation in PYDANTIC_DATETIMES or (
        isclass(annotation) and issubclass(annotation, datetime)
    )

# ruff: noqa: S311, S105
import json
import os
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text  # noqa: TID251
from sqlalchemy.orm import Session
from starlette.routing import _DefaultLifespan

from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype, Scope
from app.authorization.sync import AuthorizationSync
from app.core.auth.device_flows.service import verify_auth_header
from app.core.authz import Action
from app.core.context import _pending_events
from app.core.logging import logger
from app.core.webhooks.events import V2Event
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.database.database import Base, get_system_db_session
from app.main import app
from app.settings import settings
from tests.factories import reset_unique_fakers
from tests.factories.admin_elevation import AdminElevationFactory
from tests.fixtures.fake_plugin.schema import FakeTechnicalAssetConfiguration
from tests.session_util import commit, rules_out_of_step

from . import RollbackSession, TestingSessionLocal, engine, rollback_sessionmaker
from .factories.data_product_type import DataProductTypeFactory
from .factories.domain import DomainFactory
from .factories.output_port_access_type import OutputPortAccessTypeFactory
from .factories.user import UserFactory

SHARD_DURATIONS = Path(__file__).with_name("shard_durations.json")
_file_seconds: defaultdict[str, float] = defaultdict(float)


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """With PYTEST_SHARD=k/n, keep only the k-th of n shards, so CI can split the
    suite across machines. Whole files go to a shard, the slowest first to the
    least loaded, so the shards take about as long and every machine picks the same
    split. A file's time comes from shard_durations.json; a file it doesn't list is
    estimated from its number of tests."""
    shard = os.environ.get("PYTEST_SHARD")
    if not shard:
        return
    index, total = (int(n) for n in shard.split("/"))
    files: dict[str, list[pytest.Item]] = defaultdict(list)
    for item in items:
        files[item.nodeid.split("::")[0]].append(item)
    measured = (
        json.loads(SHARD_DURATIONS.read_text()) if SHARD_DURATIONS.exists() else {}
    )
    known = [name for name in files if name in measured]
    known_tests = sum(len(files[name]) for name in known)
    per_test = (
        sum(measured[name] for name in known) / known_tests if known_tests else 1.0
    )

    def seconds(name: str) -> float:
        return measured.get(name, len(files[name]) * per_test)

    loads = [0.0] * total
    mine: set[str] = set()
    for name in sorted(files, key=lambda f: (-seconds(f), f)):
        emptiest = loads.index(min(loads))
        loads[emptiest] += seconds(name)
        if emptiest == index - 1:
            mine.add(name)
    keep = [item for item in items if item.nodeid.split("::")[0] in mine]
    config.hook.pytest_deselected(
        items=[item for item in items if item.nodeid.split("::")[0] not in mine]
    )
    items[:] = keep


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    _file_seconds[report.nodeid.split("::")[0]] += report.duration


def pytest_sessionfinish(session: pytest.Session) -> None:
    """With PYTEST_DURATIONS_OUT set, write how long each file's tests took, for
    shard_durations.json. Under xdist, only the controller sees every worker's tests."""
    out = os.environ.get("PYTEST_DURATIONS_OUT")
    if out and not hasattr(session.config, "workerinput"):
        Path(out).write_text(
            json.dumps(
                {f: round(t, 2) for f, t in sorted(_file_seconds.items())}, indent=1
            )
            + "\n"
        )


@pytest.fixture(scope="session", autouse=True)
def setup_and_teardown_database():
    from app.db_tool import init  # noqa: E402

    settings.AUTHORIZER_AUTOLOAD_ENABLED = False
    init(force=True, seed_path=None)
    # The Casbin adapter opens its own sessions; make them join the test's
    # transaction too, so policy changes are rolled back with everything else.
    adapter = CasbinEnforcer().adapter
    adapter.session_local = rollback_sessionmaker(bind=engine)
    db = TestingSessionLocal()
    # Lets lock tests see their own row locks without a second connection.
    db.execute(text("create extension if not exists pgrowlocks"))
    _use_wall_clock_defaults(db)
    # The migrations seed rows (platforms, access types, theme settings, a
    # user, ...), but the tests expect empty tables apart from the prototype
    # roles. Clearing once here gives the clean state every test then rolls
    # back to.
    _clear_database(db)


def override_unauthenticated_get_db():
    test_db = None
    try:
        test_db = TestingSessionLocal()
        # Tests share this scoped session with the factories, so anything they
        # created is still in the cache of SQL Alchemy. We need to expire it,
        # otherwise a request reuses those objects instead of loading them
        # through the visibility filter (app.database.visibility).
        test_db.flush()
        test_db.expire_all()
        yield test_db
        test_db.commit()  # allow-commit
    finally:
        if test_db:
            test_db.close()


session = pytest.fixture(override_unauthenticated_get_db)

from app.core.auth import jwt  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def mock_oidc_config():
    """Mock OIDCConfiguration globally before any test runs."""
    mock_instance = MagicMock()
    mock_instance.client_id = "test_client_id"
    mock_instance.client_secret = "test_client_secret"
    mock_instance.redirect_uri = "http://test-redirect-uri"
    mock_instance.token_endpoint = "http://test-token-endpoint"
    mock_instance.authorization_endpoint = "http://test-authorization-endpoint"
    mock_instance.provider.name = "test-provider"
    # Force override the existing instance in `jwt.py`
    jwt.oidc = mock_instance


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    # Disable lifespan for testing
    app.router.lifespan_context = _DefaultLifespan(app.router)

    app.dependency_overrides[get_system_db_session] = override_unauthenticated_get_db
    app.dependency_overrides[verify_auth_header] = lambda: "test"

    with TestClient(app) as test_client:
        yield test_client
        app.dependency_overrides.clear()


@pytest.fixture
def everyone_role_permissions(session: Session):
    def everyone_role() -> Role:
        role = session.scalar(
            select(Role)
            .where(Role.prototype == Prototype.EVERYONE)
            .where(Role.scope == Scope.GLOBAL)
        )
        assert role is not None, "Failed to find the global 'everyone' role"
        return role

    @contextmanager
    def _change_permissions(*, permissions: list[Action] | None = None):
        role = everyone_role()
        if permissions is None:
            raise Exception("Permissions must be provided")

        original_permissions = list(role.permissions or [])
        next_permissions = [int(action) for action in permissions]

        role.permissions = next_permissions
        AuthorizationSync(session).invalidate(role)
        commit(session)

        try:
            yield
        finally:
            role = everyone_role()
            assert role is not None, "Failed to find the global 'everyone' role"
            role.permissions = original_permissions
            AuthorizationSync(session).invalidate(role)
            commit(session)

    return _change_permissions


@pytest.fixture
def default_data_product_payload() -> dict[str, Any]:
    data_product_type = DataProductTypeFactory()
    user = UserFactory()
    domain = DomainFactory()
    return {
        "name": "Test Data Product",
        "description": "Test Description",
        "namespace": "test-data_product",
        "tags": [],
        "type_id": str(data_product_type.id),
        "owners": [str(user.id)],
        "domain_id": str(domain.id),
    }


@pytest.fixture(scope="session", autouse=True)
def drop_events_outside_request_warning() -> None:
    # Factories and direct service calls write outside a request on purpose.
    logger.addFilter(
        lambda record: (
            not record.getMessage().startswith(
                "Events queued outside of a request context"
            )
        )
    )


@pytest.fixture(autouse=True)
def clear_db(request: pytest.FixtureRequest) -> Iterator[None]:
    """Roll back everything a test wrote, or clear the tables after one that commits."""
    if request.node.get_closest_marker("commits"):
        yield
        TestingSessionLocal.close()
        _use_wall_clock_defaults(TestingSessionLocal())
        _clear_database(TestingSessionLocal())
    else:
        drift: dict[str, list[tuple[str, ...]]] = {}
        with engine.connect() as connection:
            transaction = connection.begin()
            RollbackSession.rollback_connection = connection
            try:
                yield
                if not request.node.get_closest_marker("seeds_casbin"):
                    drift = rules_out_of_step(TestingSessionLocal())
            finally:
                RollbackSession.rollback_connection = None
                TestingSessionLocal.close()
                transaction.rollback()
        CasbinEnforcer().reload()
        assert not drift, (
            f"Casbin differs from the rules the database stands for: {drift}."
            " Report the write with AuthorizationSync(db).invalidate(...), or build the rule"
            " in app/authorization/casbin/sources.py."
        )
    reset_unique_fakers()


def _use_wall_clock_defaults(session: Session) -> None:
    """Make column defaults like created_on use the current time.

    These defaults use CURRENT_TIMESTAMP, which Postgres fixes at the start of
    the transaction. Since a whole test now runs in one transaction, every row
    it creates would get the same timestamp, and tests that sort by or compare
    those timestamps (e.g. newest announcement first) would become flaky.
    clock_timestamp() returns the actual time, like separate transactions did.

    Only the column defaults are changed; app queries keep CURRENT_TIMESTAMP,
    because the volatile clock_timestamp() makes filters on it too slow.
    """
    columns = session.execute(
        text(
            "select table_name, column_name from information_schema.columns"
            " where table_schema = 'public'"
            " and column_default ilike '%current_timestamp%'"
        )
    )
    for table, column in columns.all():
        session.execute(
            text(
                f'alter table "{table}" alter column "{column}"'
                " set default timezone('utc', clock_timestamp())"
            )
        )
    session.commit()  # allow-commit


def _clear_database(session: Session) -> None:
    truncate_tables = [
        table
        for table in Base.metadata.tables
        if table not in {"casbin_rule", "roles", "alembic_version"}
    ]
    session.execute(text(f"TRUNCATE TABLE {', '.join(truncate_tables)}"))
    roles_table = Base.metadata.tables.get("roles")
    if roles_table is not None:
        session.execute(roles_table.delete().where(roles_table.c.prototype == 0))
    AuthorizationSync.rebuild(session)
    session.commit()  # allow-commit


@pytest.fixture(autouse=True)
def default_output_port_access_types(clear_db: None) -> None:
    for access_function in OutputPortAccessFunction:
        OutputPortAccessTypeFactory(access_function=access_function)


@pytest.fixture
def admin() -> UserFactory:
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    AdminElevationFactory(user_id=user.id)
    return user


@pytest.fixture
def enforcer() -> CasbinEnforcer:
    return CasbinEnforcer()


@contextmanager
def webhook_v2_config(url: str | None = "http://test-v2.example.com/hook"):
    original = settings.WEBHOOK_V2_URL
    settings.WEBHOOK_V2_URL = url
    try:
        yield
    finally:
        settings.WEBHOOK_V2_URL = original


@contextmanager
def webhook_v2_input_port_events_from_technical_asset_output_port_link(
    enabled: bool = True,
):
    original = (
        settings.WEBHOOK_V2_TECHNICAL_ASSET_OUTPUT_PORT_LINKS_TRIGGER_INPUT_PORT_EVENTS
    )
    settings.WEBHOOK_V2_TECHNICAL_ASSET_OUTPUT_PORT_LINKS_TRIGGER_INPUT_PORT_EVENTS = (
        enabled
    )
    try:
        yield
    finally:
        settings.WEBHOOK_V2_TECHNICAL_ASSET_OUTPUT_PORT_LINKS_TRIGGER_INPUT_PORT_EVENTS = original


class CapturedEventsMock:
    def __init__(self) -> None:
        self.captured_events: list[V2Event] = []

    def record(self, event: V2Event) -> None:
        self.captured_events.append(event)


@pytest.fixture
def capture_events() -> Iterator["CapturedEventsMock"]:
    mock = CapturedEventsMock()

    def _queue_event(event: V2Event) -> None:
        if _pending_events.get() is None or not settings.WEBHOOK_V2_URL:
            return
        mock.record(event)

    def _queue_events(events: list[V2Event]) -> None:
        if _pending_events.get() is None or not settings.WEBHOOK_V2_URL:
            return
        for event in events:
            mock.record(event)

    with (
        patch("app.core.context.queue_event", side_effect=_queue_event),
        patch("app.core.context.queue_events", side_effect=_queue_events),
        patch("app.database.event_mixin.queue_events", side_effect=_queue_events),
        webhook_v2_config(),
    ):
        yield mock


@pytest.fixture
def unshareable_fake_plugin(monkeypatch):
    monkeypatch.setattr(
        FakeTechnicalAssetConfiguration,
        "_platform_metadata",
        FakeTechnicalAssetConfiguration.get_platform_metadata().model_copy(
            update={"shareable": False}
        ),
    )

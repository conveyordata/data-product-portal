from threading import Event, current_thread
from time import monotonic
from unittest.mock import Mock

import pytest

from app.authorization.casbin import watchers
from app.authorization.casbin.watchers import PollingWatcher, watcher_from_settings
from app.settings import settings


@pytest.fixture
def watcher():
    polling = PollingWatcher(0.01)
    try:
        yield polling
    finally:
        polling.close()
        if polling._thread.ident is not None:
            polling._thread.join(2)
            assert not polling._thread.is_alive()


class TestPollingWatcher:
    def test_polls_until_closed(self, watcher: PollingWatcher):
        repeated = Event()
        calls = 0

        def reload() -> None:
            nonlocal calls
            calls += 1
            if calls == 2:
                repeated.set()

        start = monotonic()
        watcher.set_update_callback(reload)
        assert repeated.wait(2)
        assert monotonic() - start >= 2 * watcher._interval
        watcher.close()
        watcher._thread.join(2)
        assert not watcher._thread.is_alive()

    def test_replaces_callback_on_the_same_thread(self, watcher: PollingWatcher):
        first, second = Event(), Event()
        watcher.set_update_callback(first.set)
        assert first.wait(2)
        thread = watcher._thread

        def replacement() -> None:
            if current_thread() is thread:
                second.set()

        watcher.set_update_callback(replacement)
        assert second.wait(2)
        assert watcher._thread is thread

    def test_logs_failure_and_keeps_polling(self, watcher: PollingWatcher, monkeypatch):
        logger = Mock()
        monkeypatch.setattr(watchers, "logger", logger)
        recovered = Event()

        attempts = 0

        def reload() -> None:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise RuntimeError("database unavailable")
            recovered.set()

        watcher.set_update_callback(reload)
        assert recovered.wait(2)
        logger.exception.assert_called_once_with(
            "Reloading Casbin rules from the table failed"
        )


class TestWatcherFromSettings:
    def test_enabled(self, monkeypatch):
        monkeypatch.setattr(settings, "AUTHORIZER_AUTOLOAD_ENABLED", True)
        monkeypatch.setattr(settings, "AUTHORIZER_AUTOLOAD_INTERVAL", 17)

        watcher = watcher_from_settings()

        assert isinstance(watcher, PollingWatcher)
        assert watcher._interval == 17
        assert watcher._thread.ident is None

    def test_disabled(self, monkeypatch):
        monkeypatch.setattr(settings, "AUTHORIZER_AUTOLOAD_ENABLED", False)

        assert watcher_from_settings() is None

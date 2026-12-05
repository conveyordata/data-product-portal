from threading import Event, Thread
from typing import Callable

from casbin.persist.watcher import Watcher

from app.core.logging import logger
from app.settings import settings


class PollingWatcher(Watcher):
    """Reloads this replica every `interval` seconds, which picks up what other
    replicas committed."""

    # shortcut: other replicas lag up to `interval` behind a commit; upgrade with a
    # LISTEN/NOTIFY watcher whose `update` CasbinSync calls after each commit

    def __init__(self, interval: float) -> None:
        self._interval = interval
        self._closed = Event()
        self._reload: Callable[[], None] = lambda: None
        self._thread = Thread(target=self._poll, daemon=True)

    def set_update_callback(self, func: Callable[[], None]) -> None:
        self._reload = func
        if self._thread.ident is None:
            self._thread.start()

    def close(self) -> None:
        self._closed.set()

    def _poll(self) -> None:
        while not self._closed.wait(self._interval):
            try:
                self._reload()
            except Exception:
                logger.exception("Reloading Casbin rules from the table failed")


def watcher_from_settings() -> Watcher | None:
    if settings.AUTHORIZER_AUTOLOAD_ENABLED:
        return PollingWatcher(settings.AUTHORIZER_AUTOLOAD_INTERVAL)
    return None

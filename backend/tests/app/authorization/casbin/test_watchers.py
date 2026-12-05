from threading import Event, active_count

from app.authorization.casbin.watchers import PollingWatcher


class TestPollingWatcher:
    def test_set_update_callback__calls_it_every_interval_until_closed(self):
        watcher = PollingWatcher(0.01)
        called = Event()

        watcher.set_update_callback(called.set)

        assert called.wait(1)
        watcher.close()

    def test_set_update_callback__replaces_the_callback_in_the_same_thread(self):
        watcher = PollingWatcher(0.01)
        called = Event()
        threads = active_count()

        watcher.set_update_callback(lambda: None)
        watcher.set_update_callback(called.set)

        assert called.wait(1)
        assert active_count() == threads + 1
        watcher.close()

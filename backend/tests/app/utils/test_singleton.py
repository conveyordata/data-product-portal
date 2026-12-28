import time
from threading import Thread

from app.utils.singleton import Singleton


class TestSingleton:
    def test_call__builds_one_instance_for_concurrent_callers(self):
        built = []

        class Slow(metaclass=Singleton):
            def __init__(self) -> None:
                time.sleep(0.05)
                built.append(self)

        threads = [Thread(target=Slow) for _ in range(5)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert len(built) == 1

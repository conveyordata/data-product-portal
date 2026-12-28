import asyncio
import uuid

import pytest

from sdk.provisioner.reconcile_queue import (
    DEFAULT_DELAY,
    DelayingDeduplicatingQueue,
    RateLimiter,
)


def test_rate_limiter_backoff_progression():
    rl = RateLimiter(base_delay=1.0, max_delay=10.0, factor=2.0)
    key = uuid.uuid4()
    assert rl.when(key) == 1.0
    assert rl.when(key) == 2.0
    assert rl.when(key) == 4.0
    assert rl.when(key) == 8.0
    assert rl.when(key) == 10.0  # capped
    rl.forget(key)
    assert rl.when(key) == 1.0


def test_queue_default_delay():
    q = DelayingDeduplicatingQueue()
    assert q.default_delay == DEFAULT_DELAY


def test_rate_limiter_caps_delay_without_overflow():
    rl = RateLimiter(base_delay=1.0, max_delay=60.0, factor=2.0)
    key = uuid.uuid4()
    delays = [rl.when(key) for _ in range(2000)]
    assert delays[-1] == 60.0
    assert rl.failures(key) == 2000


async def test_re_add_while_processing_keeps_its_delay():
    q = DelayingDeduplicatingQueue(default_delay=0.0)
    key = uuid.uuid4()
    await q.add(key)
    assert await q.get() == key

    await q.add(key, delay=0.3)
    await q.done(key)

    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(q.get(), timeout=0.15)
    assert await asyncio.wait_for(q.get(), timeout=1.0) == key


async def test_re_add_while_processing_keeps_earliest_ready_time():
    q = DelayingDeduplicatingQueue(default_delay=0.0)
    key = uuid.uuid4()
    await q.add(key)
    assert await q.get() == key

    await q.add(key, delay=10.0)
    await q.add(key, delay=0.0)
    await q.done(key)

    assert await asyncio.wait_for(q.get(), timeout=0.5) == key

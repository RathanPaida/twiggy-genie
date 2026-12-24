"""Rate limits, turn serialization and minimal event records."""
import asyncio
import secrets
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from threading import Lock
from time import time
from weakref import WeakValueDictionary

from fastapi import HTTPException
from redis import Redis
from redis.asyncio import Redis as AsyncRedis

from .config import REDIS_URL
from .db import AuditEvent, SessionLocal

windows = defaultdict(deque)
mutex = Lock()
locks = WeakValueDictionary()
shared = Redis.from_url(REDIS_URL) if REDIS_URL else None


def limit(key, count, seconds=60):
    stamp = time()
    if shared:
        key = "twiggy:limit:" + key
        with shared.pipeline() as tx:
            tx.zremrangebyscore(key, "-inf", stamp - seconds)
            tx.zadd(key, {secrets.token_hex(12): stamp})
            tx.zcard(key)
            tx.expire(key, seconds)
            hits = tx.execute()[2]
    else:
        with mutex:
            recent = windows[key]
            while recent and recent[0] <= stamp - seconds:
                recent.popleft()
            if len(recent) < count:
                recent.append(stamp)
                return
            hits = len(recent) + 1
    if hits > count:
        raise HTTPException(429, "Too many attempts. Try again shortly.", headers={"Retry-After": str(seconds)})


@asynccontextmanager
async def turn_lock(uid):
    if not REDIS_URL:
        async with locks.setdefault(uid, asyncio.Lock()):
            yield
        return
    async with AsyncRedis.from_url(REDIS_URL, socket_timeout=5) as client:
        lock = client.lock(f"lock:chat:{uid}", timeout=60, blocking_timeout=30, thread_local=False)
        async with lock:
            async def renew():
                while True:
                    await asyncio.sleep(20)
                    await lock.reacquire()

            async with asyncio.TaskGroup() as tasks:
                worker = tasks.create_task(renew())
                try:
                    yield
                finally:
                    worker.cancel()


def audit(db, uid, source, action, **detail):
    db.add(AuditEvent(user_id=uid, source=source, action=action, detail=detail))


def refusal(uid, source, code):
    # Run after the failed commerce transaction has rolled back.
    with SessionLocal.begin() as db:
        audit(db, uid, source, "refusal", code=code)

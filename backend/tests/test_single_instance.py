from __future__ import annotations

import pytest
from workers.single_instance import WorkerLock


def _unique_name() -> str:
    import uuid

    return f"AI_Smart_MT5_Test_{uuid.uuid4().hex}"


def test_mutex_allows_one_owner_and_release() -> None:
    first = WorkerLock(name=_unique_name())
    second = WorkerLock(name=first.name)
    assert first.acquire() is True
    assert second.acquire() is False
    first.release()
    assert second.acquire() is True
    second.release()


def test_lock_is_reusable_after_release() -> None:
    lock = WorkerLock(name=_unique_name())
    assert lock.acquire() is True
    lock.release()
    assert lock.acquire() is True
    lock.release()


def test_lock_reports_holder_when_reentered() -> None:
    lock = WorkerLock(name=_unique_name())
    assert lock.acquire() is True
    with pytest.raises(RuntimeError):
        with lock:
            pass
    lock.release()

"""
Tests for W1-04: Commit only on mutating requests in get_session.

Verifies:
1. Read-only requests (GET/HEAD/OPTIONS/TRACE) skip session.commit().
2. Mutating requests (POST/PUT/PATCH/DELETE) commit pending changes when session.new/dirty/deleted is non-empty.
3. Standalone invocations (request=None) commit pending mutations cleanly.
4. If an exception occurs, session.rollback() is invoked.
"""

import pytest
from unittest.mock import AsyncMock
from starlette.requests import Request
from app.database import get_session


def _make_dummy_request(method: str) -> Request:
    scope = {
        "type": "http",
        "method": method.upper(),
        "path": "/test",
        "headers": [],
    }
    return Request(scope)


class _MockSessionCtx:
    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *args):
        pass


@pytest.mark.asyncio
async def test_get_session_skips_commit_on_get_request():
    """GET requests must never issue a commit."""
    req = _make_dummy_request("GET")
    mock_session = AsyncMock()
    mock_session.is_active = True
    mock_session.new = set()
    mock_session.dirty = set()
    mock_session.deleted = set()

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.database.async_session", lambda: _MockSessionCtx(mock_session))

        async for s in get_session(request=req):
            assert s is mock_session

        mock_session.commit.assert_not_called()
        mock_session.close.assert_called_once()


@pytest.mark.asyncio
async def test_get_session_commits_on_post_with_pending_mutations():
    """POST request with new/dirty/deleted objects must invoke commit."""
    req = _make_dummy_request("POST")
    mock_session = AsyncMock()
    mock_session.is_active = True
    mock_session.new = {object()}
    mock_session.dirty = set()
    mock_session.deleted = set()

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.database.async_session", lambda: _MockSessionCtx(mock_session))

        async for s in get_session(request=req):
            assert s is mock_session

        mock_session.commit.assert_called_once()
        mock_session.close.assert_called_once()


@pytest.mark.asyncio
async def test_get_session_skips_commit_on_post_without_pending_mutations():
    """POST request that already committed (empty new/dirty/deleted) does not issue duplicate commit."""
    req = _make_dummy_request("POST")
    mock_session = AsyncMock()
    mock_session.is_active = True
    mock_session.new = set()
    mock_session.dirty = set()
    mock_session.deleted = set()

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.database.async_session", lambda: _MockSessionCtx(mock_session))

        async for s in get_session(request=req):
            assert s is mock_session

        mock_session.commit.assert_not_called()
        mock_session.close.assert_called_once()


@pytest.mark.asyncio
async def test_get_session_rolls_back_on_exception():
    """Unhandled exception must trigger rollback."""
    req = _make_dummy_request("POST")
    mock_session = AsyncMock()
    mock_session.is_active = True

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.database.async_session", lambda: _MockSessionCtx(mock_session))

        gen = get_session(request=req)
        s = await gen.__anext__()
        assert s is mock_session
        with pytest.raises(ValueError, match="Boom"):
            await gen.athrow(ValueError("Boom"))

        mock_session.rollback.assert_called_once()
        mock_session.commit.assert_not_called()
        mock_session.close.assert_called_once()


@pytest.mark.asyncio
async def test_get_session_without_request_commits_if_mutated():
    """Standalone scripts/tests (request=None) commit when changes exist."""
    mock_session = AsyncMock()
    mock_session.is_active = True
    mock_session.new = set()
    mock_session.dirty = {object()}
    mock_session.deleted = set()

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.database.async_session", lambda: _MockSessionCtx(mock_session))

        async for s in get_session(request=None):
            assert s is mock_session

        mock_session.commit.assert_called_once()
        mock_session.close.assert_called_once()

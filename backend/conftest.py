import pytest
from app.database import engine


@pytest.fixture(autouse=True)
def reset_engine_pool():
    yield
    engine.sync_engine.pool = engine.sync_engine.pool.recreate()

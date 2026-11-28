import pytest


@pytest.fixture(autouse=True)
def reset_process_rate_limiter():
    """Keep test cases isolated from the in-memory production limiter."""
    from app.main import _rate_hits

    _rate_hits.clear()
    yield
    _rate_hits.clear()

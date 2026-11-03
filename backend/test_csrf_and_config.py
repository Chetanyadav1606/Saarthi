"""P0-11: CSRF and config fail-closed tests.

Verifies:
1. Production configuration fails closed on default secret, invalid JWT expiry,
   payment test/demo modes, dev-token shortcut, wildcard CORS, empty CORS, and LAN/local origins.
2. Development configuration allows local defaults.
3. Access token expiry defaults to 60 minutes.
4. CSRFMiddleware permits safe methods (GET/HEAD/OPTIONS/TRACE).
5. CSRFMiddleware exempts public auth routes (/api/v1/auth/*) and docs.
6. CSRFMiddleware validates Origin and Referer headers against allowed origins.
7. CSRFMiddleware prevents prefix hijacking on Referer (e.g. allowed.com.evil.com).
8. CSRFMiddleware fails closed on absent Origin and Referer in production,
   while allowing absent headers in development.
"""

import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.config import Settings
from app.middleware.csrf import CSRFMiddleware


# ============================================================================
# 1. Configuration Fail-Closed Tests
# ============================================================================

def test_jwt_access_expiry_defaults_to_60_minutes():
    """Access token expiry must default to 60 minutes (A-39, F-F44)."""
    s = Settings(_env_file=None, APP_ENV="development")
    assert s.JWT_ACCESS_TOKEN_EXPIRE_MINUTES == 60


def test_production_rejects_default_jwt_secret():
    """Production boot must fail if the default placeholder secret is used."""
    with pytest.raises(ValueError, match="JWT_SECRET_KEY must be changed"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="change-this-in-production-use-a-strong-random-key",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["https://saarthi.dev"],
        )


def test_production_rejects_short_or_empty_jwt_secret():
    """Production boot must fail if the JWT secret is too short or empty."""
    with pytest.raises(ValueError, match="at least 16 characters"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="short-secret",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["https://saarthi.dev"],
        )


def test_production_rejects_excessive_or_invalid_jwt_expiry():
    """Production boot must fail if access token expiry exceeds 24h or is <= 0."""
    with pytest.raises(ValueError, match="JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be between 1 and 1440"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60000,
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["https://saarthi.dev"],
        )

    with pytest.raises(ValueError, match="JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be between 1 and 1440"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=0,
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["https://saarthi.dev"],
        )


def test_production_rejects_razorpay_test_mode():
    """Production boot must fail if RAZORPAY_TEST_MODE is enabled."""
    with pytest.raises(ValueError, match="RAZORPAY_TEST_MODE is only allowed when APP_ENV=development"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            RAZORPAY_TEST_MODE=True,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["https://saarthi.dev"],
        )


def test_production_rejects_payment_demo_mode():
    """Production boot must fail if PAYMENT_DEMO_MODE is enabled."""
    with pytest.raises(ValueError, match="PAYMENT_DEMO_MODE is only allowed when APP_ENV=development"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=True,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["https://saarthi.dev"],
        )


def test_production_rejects_allow_dev_token():
    """Production boot must fail if ALLOW_DEV_TOKEN is enabled."""
    with pytest.raises(ValueError, match="ALLOW_DEV_TOKEN is only allowed when APP_ENV=development"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=True,
            CORS_ORIGINS=["https://saarthi.dev"],
        )


def test_production_rejects_wildcard_cors():
    """Production boot must fail if CORS origins contain a wildcard."""
    with pytest.raises(ValueError, match="Wildcard CORS origins"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["*"],
        )


def test_production_rejects_empty_cors():
    """Production boot must fail if CORS origins is empty."""
    with pytest.raises(ValueError, match="CORS_ORIGINS must be configured"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=[],
        )


def test_production_rejects_local_and_lan_cors():
    """Production boot must fail if CORS origins contain localhost or LAN IPs."""
    with pytest.raises(ValueError, match="Local and LAN origins are not allowed"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["http://192.168.0.104:3000"],
        )

    with pytest.raises(ValueError, match="Local and LAN origins are not allowed"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-12345",
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=False,
            ALLOW_DEV_TOKEN=False,
            CORS_ORIGINS=["http://localhost:3000"],
        )


def test_cors_origins_parses_comma_separated_string():
    """Comma-separated string in CORS_ORIGINS should be parsed into a clean list."""
    s = Settings(
        _env_file=None,
        APP_ENV="development",
        CORS_ORIGINS="https://app.saarthi.dev, https://admin.saarthi.dev",
    )
    assert "https://app.saarthi.dev" in s.CORS_ORIGINS
    assert "https://admin.saarthi.dev" in s.CORS_ORIGINS


def test_cors_origins_env_var_comma_separated(monkeypatch):
    """A comma-separated CORS_ORIGINS env var (as CI sets it) must not hit the JSON decoder."""
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    s = Settings(_env_file=None, APP_ENV="development", FRONTEND_URL="")
    assert s.CORS_ORIGINS == ["http://localhost:3000", "http://127.0.0.1:3000"]


def test_cors_origins_env_var_json_list(monkeypatch):
    """A JSON-list CORS_ORIGINS env var keeps working."""
    monkeypatch.setenv("CORS_ORIGINS", '["https://app.saarthi.dev", "https://admin.saarthi.dev"]')
    s = Settings(_env_file=None, APP_ENV="development", FRONTEND_URL="")
    assert s.CORS_ORIGINS == ["https://app.saarthi.dev", "https://admin.saarthi.dev"]


def test_valid_production_config_succeeds():
    """A properly configured production settings object must pass validation."""
    s = Settings(
        _env_file=None,
        APP_ENV="production",
        JWT_SECRET_KEY="production-secret-with-sufficient-entropy-12345",
        JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60,
        RAZORPAY_TEST_MODE=False,
        PAYMENT_DEMO_MODE=False,
        ALLOW_DEV_TOKEN=False,
        FRONTEND_URL="https://app.saarthi.dev",
        CORS_ORIGINS=["https://app.saarthi.dev", "https://admin.saarthi.dev"],
    )
    assert s.APP_ENV == "production"
    assert "https://app.saarthi.dev" in s.CORS_ORIGINS


# ============================================================================
# 2. CSRF Middleware Tests
# ============================================================================

def _build_test_app(app_env: str = "development", allowed_origins: list[str] = None):
    """Create a minimal Starlette test app wrapped with CSRFMiddleware."""
    origins = allowed_origins or ["http://localhost:3000", "https://saarthi.dev"]

    async def safe_handler(request: Request):
        return JSONResponse({"status": "ok", "method": request.method})

    async def state_handler(request: Request):
        return JSONResponse({"status": "modified", "method": request.method})

    routes = [
        Route("/safe", safe_handler, methods=["GET", "HEAD", "OPTIONS"]),
        Route("/mutate", state_handler, methods=["POST", "PUT", "PATCH", "DELETE"]),
        Route("/docs", safe_handler, methods=["GET", "POST"]),
        Route("/api/v1/auth/login", state_handler, methods=["POST"]),
    ]

    starlette_app = Starlette(routes=routes)
    starlette_app.add_middleware(
        CSRFMiddleware,
        allowed_origins=origins,
        app_env=app_env,
    )
    return starlette_app


def test_csrf_permits_safe_methods_without_origin():
    """GET/HEAD/OPTIONS methods should pass regardless of Origin/Referer."""
    app = _build_test_app(app_env="production")
    client = TestClient(app)

    response = client.get("/safe")
    assert response.status_code == 200

    response = client.options("/safe")
    assert response.status_code == 200


def test_csrf_exempts_auth_and_docs():
    """Auth routes and docs should bypass CSRF checks even without Origin/Referer in production."""
    app = _build_test_app(app_env="production")
    client = TestClient(app)

    # Auth login POST without Origin or Referer
    response = client.post("/api/v1/auth/login")
    assert response.status_code == 200
    assert response.json()["status"] == "modified"

    # Docs POST without Origin or Referer
    response = client.post("/docs")
    assert response.status_code == 200


def test_csrf_allows_matching_origin():
    """State-changing request with allowed Origin must succeed."""
    app = _build_test_app(app_env="production")
    client = TestClient(app)

    response = client.post("/mutate", headers={"Origin": "https://saarthi.dev"})
    assert response.status_code == 200
    assert response.json()["status"] == "modified"


def test_csrf_rejects_unauthorized_origin():
    """State-changing request with unauthorized Origin must be rejected with 403."""
    app = _build_test_app(app_env="production")
    client = TestClient(app)

    response = client.post("/mutate", headers={"Origin": "https://evil.attacker.com"})
    assert response.status_code == 403
    assert response.json() == {"detail": "CSRF verification failed"}


def test_csrf_allows_matching_referer():
    """State-changing request with matching Referer must succeed."""
    app = _build_test_app(app_env="production")
    client = TestClient(app)

    # Exact match
    response = client.post("/mutate", headers={"Referer": "https://saarthi.dev"})
    assert response.status_code == 200

    # Subpath match
    response = client.post("/mutate", headers={"Referer": "https://saarthi.dev/dashboard/profile"})
    assert response.status_code == 200


def test_csrf_rejects_unauthorized_referer():
    """State-changing request with unauthorized Referer must be rejected."""
    app = _build_test_app(app_env="production")
    client = TestClient(app)

    response = client.post("/mutate", headers={"Referer": "https://evil.attacker.com/page"})
    assert response.status_code == 403
    assert response.json() == {"detail": "CSRF verification failed"}


def test_csrf_rejects_referer_prefix_hijacking():
    """Attacker domain starting with allowed domain must be rejected (e.g. saarthi.dev.attacker.com)."""
    app = _build_test_app(app_env="production", allowed_origins=["https://saarthi.dev"])
    client = TestClient(app)

    response = client.post("/mutate", headers={"Referer": "https://saarthi.dev.evil.com/page"})
    assert response.status_code == 403
    assert response.json() == {"detail": "CSRF verification failed"}


def test_csrf_fails_closed_without_headers_in_production():
    """State-changing requests in production must fail closed when neither Origin nor Referer is provided (A-05)."""
    app = _build_test_app(app_env="production")
    client = TestClient(app)

    response = client.post("/mutate")
    assert response.status_code == 403
    assert response.json() == {"detail": "CSRF verification failed"}

    response = client.patch("/mutate")
    assert response.status_code == 403

    response = client.delete("/mutate")
    assert response.status_code == 403


def test_csrf_allows_absent_headers_in_development():
    """Development environment permits absent Origin/Referer for curl/postman/test convenience."""
    app = _build_test_app(app_env="development")
    client = TestClient(app)

    response = client.post("/mutate")
    assert response.status_code == 200
    assert response.json()["status"] == "modified"


def test_sql_echo_defaults_to_false():
    """W1-03: SQL_ECHO must default to False even in development."""
    s = Settings(_env_file=None, APP_ENV="development")
    assert s.SQL_ECHO is False


def test_sql_echo_explicit_flag():
    """W1-03: Explicit SQL_ECHO=True or SQL_ECHO=1 is honored."""
    s = Settings(_env_file=None, APP_ENV="development", SQL_ECHO=True)
    assert s.SQL_ECHO is True


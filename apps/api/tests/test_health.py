from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


def test_health_reports_injected_settings():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(environment="test")

    response = TestClient(app).get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app": "Cognio AI", "environment": "test"}

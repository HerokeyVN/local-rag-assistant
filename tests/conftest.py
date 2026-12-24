import pytest
from fastapi.testclient import TestClient

from app.adapters.memory_repository import MemoryRepository
from app.config import Settings
from app.main import create_app


@pytest.fixture()
def settings():
    return Settings(jwt_secret="test-secret", seed_demo=True)


@pytest.fixture()
def client(settings):
    app = create_app(settings=settings, repository=MemoryRepository())
    return TestClient(app)


def login(client, username, password):
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}

"""Service errors become the same responses HTTPException gave: their status and {"detail"}."""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.errors import Conflict, Forbidden, Invalid, NotFound, Unavailable


@pytest.mark.parametrize(
    ("error", "status"),
    [(Invalid, 422), (NotFound, 404), (Forbidden, 403), (Conflict, 409), (Unavailable, 503)],
)
def test_each_service_error_is_its_status_and_message(error, status):
    path = f"/__test/service-error/{status}"

    @app.get(path)
    def refuse():
        raise error("Explained to the user.")

    try:
        response = TestClient(app).get(path)
    finally:
        app.router.routes = [
            route for route in app.router.routes if getattr(route, "path", None) != path
        ]
    assert response.status_code == status
    assert response.json() == {"detail": "Explained to the user."}

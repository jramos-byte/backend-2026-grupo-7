"""Configuración común segura para ejecutar la suite local."""
import os

import pytest

# Deben existir antes de importar app.main y los módulos de seguridad.
os.environ.setdefault("JWT_SECRET", "test-only-secret-key-at-least-32-bytes")
os.environ.setdefault(
    "ALLOWED_ORIGINS",
    "http://testserver,http://127.0.0.1:8000,http://localhost:8000",
)
# Permite que TestClient conserve la cookie de refresh por HTTP local.
os.environ.setdefault("COOKIE_SECURE", "false")


def pytest_collection_modifyitems(items):
    for item in items:
        path_parts = {part.lower() for part in item.path.parts}
        if "unit" in path_parts:
            item.add_marker(pytest.mark.unit)
        elif "integration" in path_parts:
            item.add_marker(pytest.mark.integration)
        elif "e2e" in path_parts:
            item.add_marker(pytest.mark.e2e)
        elif "tests_manual" in path_parts:
            item.add_marker(pytest.mark.integration)


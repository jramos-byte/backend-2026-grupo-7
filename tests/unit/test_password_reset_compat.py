"""Compatibilidad con el trabajo de B (infrastructure/security/jwt.py y password.py).

Sin efectos globales: JWT_SECRET se define con monkeypatch (se restaura al terminar) y el
módulo de B se importa dentro del fixture, no al importar este archivo. Se omiten solas
si esos módulos aún no existen en la rama.
"""

import importlib
import importlib.util
import sys
import time

import jwt
import pytest

from infrastructure.security import reset_token as rt

SECRET = "x" * 40
B_JWT = "infrastructure.security.jwt"


@pytest.fixture
def b_jwt(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    if importlib.util.find_spec(B_JWT) is None:
        pytest.skip("jwt.py de B aún no está en esta rama")
    sys.modules.pop(
        B_JWT, None
    )  # B lee JWT_SECRET al importar: se reimporta con el valor del test
    try:
        yield importlib.import_module(B_JWT)
    finally:
        sys.modules.pop(B_JWT, None)


def test_reset_token_se_firma_con_jwt_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    token, _, _ = rt.create_reset_token(5, int(time.time()))
    data = jwt.decode(token, SECRET, algorithms=["HS256"], issuer=rt.ISSUER)
    assert data["sub"] == "5" and data["purpose"] == "password_reset"


def test_access_token_de_b_no_sirve_como_token_de_recuperacion(b_jwt):
    access = b_jwt.create_access_token(5, token_version=0)
    with pytest.raises(rt.ResetTokenError):
        rt.decode_reset_token(access)


def test_token_de_recuperacion_no_sirve_como_access_token(b_jwt):
    token, _, _ = rt.create_reset_token(5, int(time.time()))
    with pytest.raises(jwt.InvalidTokenError):
        b_jwt.verify_access_token(token)


def test_sin_jwt_secret_falla(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.setattr(rt, "load_dotenv", lambda *a, **k: None, raising=False)
    with pytest.raises(RuntimeError):
        rt.get_secret()


def test_password_de_b_usa_argon2id_y_su_politica():
    pytest.importorskip("argon2")
    if importlib.util.find_spec("infrastructure.security.password") is None:
        pytest.skip("password.py de B aún no está en esta rama")
    pw = importlib.import_module("infrastructure.security.password")
    assert pw.hash_password("clave-segura-123").startswith("$argon2id$")
    with pytest.raises(ValueError):
        pw.validar_password("corta")

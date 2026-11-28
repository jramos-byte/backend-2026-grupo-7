"""Compatibilidad con el trabajo de B (infrastructure/security/jwt.py y password.py).

Se omiten solas si esos módulos aún no existen en la rama.
"""
import importlib
import os
import sys
import time

import pytest

SECRET = "x" * 40
os.environ["JWT_SECRET"] = SECRET  # B lee JWT_SECRET al importar su módulo

b_jwt = pytest.importorskip("infrastructure.security.jwt")
import jwt  # noqa: E402

from infrastructure.security import reset_token as rt  # noqa: E402


def test_reset_token_se_firma_con_jwt_secret():
    token, _, _ = rt.create_reset_token(5, int(time.time()))
    data = jwt.decode(token, SECRET, algorithms=["HS256"], issuer=rt.ISSUER)
    assert data["sub"] == "5" and data["purpose"] == "password_reset"


def test_access_token_de_b_no_sirve_como_token_de_recuperacion():
    access = b_jwt.create_access_token(5, token_version=0)
    with pytest.raises(rt.ResetTokenError):
        rt.decode_reset_token(access)


def test_token_de_recuperacion_no_sirve_como_access_token():
    token, _, _ = rt.create_reset_token(5, int(time.time()))
    with pytest.raises(jwt.InvalidTokenError):
        b_jwt.verify_access_token(token)


def test_sin_jwt_secret_falla(monkeypatch):
    monkeypatch.delenv("JWT_SECRET")
    with pytest.raises(RuntimeError):
        rt.get_secret()


def test_password_de_b_usa_argon2id_y_su_politica():
    pytest.importorskip("argon2")
    pw = importlib.import_module("infrastructure.security.password")
    assert pw.hash_password("clave-segura-123").startswith("$argon2id$")
    with pytest.raises(ValueError):
        pw.validar_password("corta")

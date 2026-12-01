"""Unitarias aisladas (sin BD ni HTTP): repositorio falso en memoria."""

import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest

from application.services.password_reset_service import (
    InvalidResetToken,
    PasswordResetService,
    RateLimitExceeded,
    WeakPassword,
    GENERIC_REQUEST_MESSAGE,
)
from infrastructure.security import reset_token as rt
from infrastructure.security.email_sender import ConsoleEmailSender
from infrastructure.security.rate_limiter import RateLimiter

SECRET = "x" * 40


def validar_password(password: str) -> None:
    """Réplica aislada de la política de infrastructure/security/password.py (B)."""
    if len(password) < 12 or len(password) > 128:
        raise ValueError("longitud inválida")


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)


class FakeRepo:
    def __init__(self):
        self.users = {
            1: SimpleNamespace(
                id=1,
                email="a@x.cl",
                is_active=True,
                hashed_password="old",
                token_version=0,
            ),
            2: SimpleNamespace(
                id=2,
                email="b@x.cl",
                is_active=True,
                hashed_password="oldb",
                token_version=0,
            ),
        }
        self.tokens, self.revoked = {}, []
        self.commits = self.rollbacks = 0

    def get_user_by_email(self, c):
        return next((u for u in self.users.values() if u.email == c), None)

    def get_user_by_id(self, i):
        return self.users.get(i)

    def invalidate_pending_tokens(self, uid, now):
        for t in self.tokens.values():
            if t.usuario_id == uid and t.used_at is None:
                t.used_at = now

    def add_token(self, jti, uid, c, e):
        self.tokens[jti] = SimpleNamespace(
            jti=jti, usuario_id=uid, expires_at=e, used_at=None
        )

    def get_token(self, jti):
        return self.tokens.get(jti)

    def consume_token(self, jti, now):
        t = self.tokens[jti]
        if t.used_at is None and t.expires_at > now:
            t.used_at = now
            return True
        return False

    def update_password(self, uid, h):
        self.users[uid].hashed_password = h
        self.users[uid].token_version += 1

    def revoke_all_sessions(self, uid):
        self.revoked.append(uid)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def make(clock=None, limiter=None):
    repo, mail = FakeRepo(), ConsoleEmailSender()
    kw = {"clock": clock} if clock else {}
    svc = PasswordResetService(
        repo,
        mail,
        limiter or RateLimiter(50, 60),
        lambda p: "H:" + p,
        validar_password,
        lambda t: "http://t/?token=" + t,
        expose_link=True,
        **kw
    )
    return svc, repo, mail


def token_of(result):
    return result.reset_link.split("token=")[1]


def test_request_generica_igual_para_correo_existente_y_no_existente():
    svc, _, mail = make()
    a, b = svc.request_reset("a@x.cl"), svc.request_reset("nadie@x.cl")
    assert a.message == b.message == GENERIC_REQUEST_MESSAGE
    assert len(mail.outbox) == 1 and b.reset_link is None


def test_token_tiene_sujeto_proposito_expiracion_y_jti_unico():
    t1, j1, _ = rt.create_reset_token(7, int(time.time()))
    t2, j2, _ = rt.create_reset_token(7, int(time.time()))
    data = jwt.decode(t1, SECRET, algorithms=["HS256"], issuer=rt.ISSUER)
    assert (
        data["sub"] == "7"
        and data["purpose"] == "password_reset"
        and "exp" in data
        and j1 != j2
    )


def test_token_expirado_firma_invalida_y_otro_proposito_se_rechazan():
    expired, _, _ = rt.create_reset_token(1, int(time.time()) - 7200, ttl_seconds=60)
    with pytest.raises(rt.ResetTokenError):
        rt.decode_reset_token(expired)
    good, _, _ = rt.create_reset_token(1, int(time.time()))
    with pytest.raises(rt.ResetTokenError):
        rt.decode_reset_token(good, secret="y" * 40)
    access = jwt.encode(
        {
            "sub": "1",
            "purpose": "access",
            "jti": "j",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
            "iss": rt.ISSUER,
        },
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(rt.ResetTokenError):
        rt.decode_reset_token(access)
    none_alg = jwt.encode({"sub": "1"}, None, algorithm="none")
    with pytest.raises(rt.ResetTokenError):
        rt.decode_reset_token(none_alg)


def test_confirmacion_cambia_clave_incrementa_token_version_e_invalida_sesiones():
    svc, repo, _ = make()
    first = token_of(svc.request_reset("a@x.cl"))
    second = token_of(svc.request_reset("a@x.cl"))
    with pytest.raises(InvalidResetToken):
        svc.confirm_reset(first, "nueva-clave-segura-1")  # reemplazado
    svc.confirm_reset(second, "nueva-clave-segura-1")
    assert repo.users[
        1
    ].hashed_password == "H:nueva-clave-segura-1" and repo.revoked == [1]
    assert repo.users[1].token_version == 1 and repo.users[2].token_version == 0
    assert repo.users[2].hashed_password == "oldb"


def test_token_es_de_un_solo_uso():
    svc, _, _ = make()
    tok = token_of(svc.request_reset("a@x.cl"))
    svc.confirm_reset(tok, "nueva-clave-segura-1")
    with pytest.raises(InvalidResetToken):
        svc.confirm_reset(tok, "otra-clave-segura-22")


def test_clave_debil_no_consume_el_token():
    svc, _, _ = make()
    tok = token_of(svc.request_reset("a@x.cl"))
    with pytest.raises(WeakPassword):
        svc.confirm_reset(tok, "corta")
    svc.confirm_reset(tok, "nueva-clave-segura-1")  # sigue vigente


def test_token_no_sirve_para_otra_cuenta():
    svc, repo, _ = make()
    tok, jti, exp = rt.create_reset_token(2, int(time.time()))  # firmado válido, sub=2
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    repo.add_token(
        jti, 1, now, now + timedelta(minutes=5)
    )  # registro es de la cuenta 1
    with pytest.raises(InvalidResetToken):
        svc.confirm_reset(tok, "nueva-clave-segura-1")
    assert (
        repo.users[1].hashed_password == "old"
        and repo.users[2].hashed_password == "oldb"
    )


def test_token_expira_segun_el_reloj_del_servicio():
    now = [datetime(2026, 1, 1, 12, 0)]
    svc, _, _ = make(clock=lambda: now[0])
    # el JWT se firma con iat real; el registro caduca con el reloj inyectado
    tok = token_of(svc.request_reset("a@x.cl"))
    now[0] += timedelta(hours=1)
    with pytest.raises(InvalidResetToken):
        svc.confirm_reset(tok, "nueva-clave-segura-1")


def test_limite_de_intentos_y_politica_de_clave():
    svc, _, _ = make(limiter=RateLimiter(2, 60))
    svc.request_reset("a@x.cl")
    svc.request_reset("a@x.cl")
    with pytest.raises(RateLimitExceeded):
        svc.request_reset("a@x.cl")
    with pytest.raises(ValueError):
        validar_password("a" * 11)
    validar_password("a" * 12)


def test_si_falla_la_revocacion_de_sesiones_no_se_confirma_nada():
    svc, repo, _ = make()
    tok = token_of(svc.request_reset("a@x.cl"))
    commits_antes = repo.commits

    def boom(uid):
        raise RuntimeError("fallo de BD")

    repo.revoke_all_sessions = boom
    with pytest.raises(RuntimeError):
        svc.confirm_reset(tok, "nueva-clave-segura-1")
    assert (
        repo.rollbacks == 1 and repo.commits == commits_antes
    )  # el commit único nunca ocurrió


def test_reset_confirma_todo_en_un_solo_commit():
    svc, repo, _ = make()
    tok = token_of(svc.request_reset("a@x.cl"))
    commits_antes = repo.commits
    svc.confirm_reset(tok, "nueva-clave-segura-1")
    assert repo.commits == commits_antes + 1

from unittest.mock import MagicMock
from application.services.auth_service import AuthServicio
from infrastructure.models.models import SessionUsuario
from infrastructure.security.refresh import hash_refresh_token


def test_logout_revoca_familia():
    user_repo = MagicMock()
    session_repo = MagicMock()

    sesion = SessionUsuario(
        id=1,
        user_id=1,
        family_id="familia-prueba",
        is_revoked=False,
    )

    session_repo.get_by_refresh_token_for_update.return_value = sesion

    servicio = AuthServicio(user_repo, session_repo)

    servicio.logout("refresh-original")

    session_repo.revoke_family.assert_called_once_with(
        "familia-prueba"
    )


def test_logout_busca_por_hash():
    user_repo = MagicMock()
    session_repo = MagicMock()

    session_repo.get_by_refresh_token_for_update.return_value = None

    servicio = AuthServicio(user_repo, session_repo)

    servicio.logout("refresh-original")

    session_repo.get_by_refresh_token_for_update.assert_called_once_with(
        hash_refresh_token("refresh-original")
    )


def test_logout_token_inexistente():
    user_repo = MagicMock()
    session_repo = MagicMock()

    session_repo.get_by_refresh_token_for_update.return_value = None

    servicio = AuthServicio(user_repo, session_repo)

    servicio.logout("token-inexistente")

    session_repo.revoke_family.assert_not_called()


def test_logout_sesion_ya_revocada():
    user_repo = MagicMock()
    session_repo = MagicMock()

    sesion = SessionUsuario(
        id=1,
        user_id=1,
        family_id="familia-prueba",
        is_revoked=True,
    )

    session_repo.get_by_refresh_token_for_update.return_value = sesion

    servicio = AuthServicio(user_repo, session_repo)

    servicio.logout("refresh-original")

    session_repo.revoke_family.assert_called_once_with(
        "familia-prueba"
    )
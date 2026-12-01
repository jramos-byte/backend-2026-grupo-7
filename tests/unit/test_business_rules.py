from datetime import datetime, timedelta, timezone

import pytest

from domain.rules import (
    BusinessRuleError,
    validate_consultation_transition,
    validate_future_appointment,
    validate_student_entry_year,
)
from infrastructure.models.models import EstadoConsulta


def test_fecha_futura_local_es_valida():
    validate_future_appointment(datetime.now() + timedelta(minutes=5))


def test_fecha_futura_con_zona_horaria_es_valida():
    validate_future_appointment(datetime.now(timezone.utc) + timedelta(minutes=5))


@pytest.mark.parametrize("offset", [timedelta(0), -timedelta(days=1)])
def test_fecha_actual_o_pasada_no_se_puede_agendar(offset):
    with pytest.raises(BusinessRuleError, match="futuras"):
        validate_future_appointment(datetime.now() + offset)


@pytest.mark.parametrize("year", [2010, 2026])
def test_anio_ingreso_en_los_limites_es_valido(year):
    validate_student_entry_year(year, current_year=2026)


@pytest.mark.parametrize("year", [2009, 2027])
def test_anio_ingreso_fuera_de_rango_es_rechazado(year):
    with pytest.raises(BusinessRuleError, match="año de ingreso"):
        validate_student_entry_year(year, current_year=2026)


def test_anio_ingreso_actual_se_usa_si_no_se_indica():
    validate_student_entry_year(datetime.now().year)


def test_consulta_pendiente_puede_marcarse_realizada():
    validate_consultation_transition(EstadoConsulta.PENDIENTE, EstadoConsulta.REALIZADA)


def test_consulta_pendiente_puede_cancelarse():
    validate_consultation_transition("pendiente", "cancelada")


def test_repetir_estado_actual_es_valido():
    validate_consultation_transition(EstadoConsulta.REALIZADA, "realizada")


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("realizada", "pendiente"),
        ("cancelada", "realizada"),
        ("realizada", "cancelada"),
    ],
)
def test_consulta_no_puede_retroceder_ni_cambiar_entre_estados_finales(current, target):
    with pytest.raises(BusinessRuleError, match="Transición"):
        validate_consultation_transition(current, target)

# Informe de pruebas automatizadas

**Fecha:** 30 de noviembre de 2026  
**Alcance:** Pruebas automatizadas y calidad  
**Entorno de verificación:** Windows, Python 3.10.11, Pytest 8.4.2 y PostgreSQL 15.

## Resultados

| Control | Resultado |
|---|---|
| Suite local sin E2E | 195 pruebas aprobadas |
| Pruebas E2E | 3 pruebas aprobadas |
| Total de pruebas aprobadas | 198 |
| Cobertura total | 89,07% |
| Cobertura mínima exigida | 85% |
| Ruff | Aprobado |
| Git diff --check | Aprobado |

## Pruebas de integración

Se utilizaron bases SQLite temporales con las migraciones de Alembic aplicadas, verificando persistencia, autenticación, autorización, rotación de refresh tokens y recuperación de contraseña.

## Pruebas E2E

Los tres escenarios se ejecutaron mediante solicitudes HTTP reales contra una instancia de FastAPI en el puerto 8001, conectada a una base PostgreSQL 15 desechable en el puerto 5434.

- Acceso y agendamiento: registro, autenticación, creación y consulta de recursos, cierre de sesión y rechazo del refresh token revocado.
- Recuperación de contraseña: uso único del token, cambio de contraseña, rechazo de la contraseña anterior e invalidación de access y refresh tokens anteriores.
- Permisos: comprobación de respuestas 401, 403 y acceso autorizado.

**Resultado:** 3 pruebas aprobadas en 3,35 segundos.

## Cobertura

La suite de 195 pruebas locales alcanzó una cobertura del 89,07%, incluyendo las ramas de ejecución y las capas app, application, domain, infrastructure y presentation, conforme a la configuración de cobertura del proyecto.

Se generó adicionalmente un informe XML mediante pytest-cov.

## Pendientes de CI/CD

Queda pendiente reproducir los resultados mediante GitHub Actions, verificar Black y validar el despliegue definitivo.

La adaptación de las pruebas de integración a PostgreSQL queda pendiente de coordinación con el equipo de CI/CD.
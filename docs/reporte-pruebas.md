# Informe de pruebas automatizadas

**Fecha:** 30 de noviembre de 2026  
**Alcance:** punto D, pruebas y calidad  
**Versión de Python usada localmente:** 3.14.7

## Resultado local

| Control | Resultado |
|---|---:|
| Suite local (`pytest -m "not e2e" --cov`) | 195 pasaron |
| Cobertura total de las capas medidas | 88,90% |
| Umbral mínimo configurado | 85% |
| Ruff (`ruff check .`) | Correcto |
| Formato de archivos nuevos de pruebas | Correcto |

La suite de integración aplica las tres migraciones Alembic sobre SQLite temporal y prueba persistencia de usuarios, credenciales, control de acceso, reutilización de refresh y recuperación de contraseña de un solo uso con revocación de sesión.

## Pruebas E2E

Se agregaron tres escenarios HTTP: acceso y agendamiento completo; recuperación de contraseña de un solo uso; y permisos de la cuenta estudiante. No se ejecutaron en esta verificación porque el entorno no tenía configurada una URL de API E2E. `pytest -m e2e` las marca como omitidas hasta definir `E2E_API_URL` y habilitar explícitamente `E2E_ALLOW_MUTATION=1` contra una base desechable.

## Alcance pendiente de CI

Los comandos y marcadores quedaron documentados para que el punto E los agregue al workflow de GitHub Actions. Este informe no afirma que exista ya una ejecución automática del pipeline.

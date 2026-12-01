# Retroalimentación y Evidencias — Rol E (DevOps / Infraestructura)

## 1. Observaciones atendidas del informe de entrega
- **CI/CD (`server-build.yml`):** se amplió la ejecución de pruebas a toda la suite con `pytest -v` (en lugar de limitarse a `tests_manual`) y se agregó el etiquetado inmutable por `${{ github.sha }}` junto a `latest` para trazabilidad de artefactos en `ghcr.io`.
- **Despliegue continuo (`deploy.yml`):** se incorporó `-fsS` (`--fail`) en `curl` para detener el workflow ante errores HTTP de la API de Kubero y se añadió verificación activa del endpoint `https://apibackends.inf.uct.cl/health`.
- **Contenedorización y seguridad (`docker-compose.yml` y `.env.example`):** se integró PostgreSQL 15 con persistencia (`postgres_data`), Adminer para inspección de base de datos, y paso de variables de entorno de seguridad (JWT, cookies, CORS y recuperación de contraseña) sin secretos versionados en el repositorio.
- **Documentación (`README.md`):** se documentó el levantamiento local con Docker, acceso a Swagger y Adminer, despliegue productivo en Kuberus UCT y el procedimiento de reversión (*rollback*).

## 2. Estado de integración y bloqueos detectados
- El gate de calidad (`test-and-lint`) detuvo el build en el PR #11 al detectar 13 archivos `.py` de la aplicación que no cumplen el formato `black --check .`.
- Se mantiene abierto el PR #11 en espera de la integración de la rama `jramos` en `main` (roles A, B, C) y de la corrección de formato/linting junto al rol D para ejecutar el pipeline completo en verde y etiquetar `v1.0`.
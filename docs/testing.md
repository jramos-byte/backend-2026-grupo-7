# Pruebas automatizadas y calidad

## Niveles

- **Unitarias (`tests/unit`)**: validan DTO, reglas de negocio, autenticación, JWT, contraseñas, refresh, recuperación y controles de acceso sin conectarse a una BD.
- **Integración (`tests/integration`)**: crean SQLite temporal por prueba, aplican `alembic upgrade head` y pasan por las rutas reales de FastAPI y los repositorios. Cubren persistencia, login, credenciales incorrectas, roles, rotación/reutilización de refresh y recuperación de contraseña de un solo uso con revocación de sesiones.
- **HTTP E2E (`tests/e2e`)**: llaman por HTTP a una API desplegada para probar agendamiento, recuperación y permisos en conjunto. Estas pruebas escriben datos y solo deben correr contra una instancia y base desechables.
- **Manuales heredadas (`tests_manual`)**: mantienen los escenarios CRUD principales del proyecto.

## Comandos

```bash
python -m pytest -m unit -v
python -m pytest -m integration -v
python -m pytest -m "not e2e" --cov --cov-report=term-missing
python -m pytest -m e2e -v
ruff check .
ruff format --check tests/unit/test_business_rules.py tests/integration tests/e2e
```

El umbral de cobertura del comando combinado es 85%. Las pruebas E2E se excluyen de la cobertura local porque dependen de un servidor externo.

## Preparar E2E de forma segura

Levanta la API contra una base **desechable**, con migraciones aplicadas, administrador de pruebas sembrado y `RESET_DELIVERY=json`. Configura:

- `E2E_API_URL`: URL base de la API.
- `E2E_ALLOW_MUTATION=1`: confirmación explícita de que la base es desechable; sin esto, se saltan las pruebas.
- `E2E_ADMIN_EMAIL` y `E2E_ADMIN_PASSWORD`: credenciales de administrador para el escenario de acceso y agendamiento.

Ejemplo para PowerShell:

```powershell
$env:E2E_API_URL = "http://127.0.0.1:8000"
$env:E2E_ALLOW_MUTATION = "1"
$env:E2E_ADMIN_EMAIL = "admin@example.com"
$env:E2E_ADMIN_PASSWORD = "<contraseña del admin E2E>"
$env:RESET_DELIVERY = "json"
python -m pytest -m e2e -v
```

## Informes y pipeline

Para guardar un reporte XML para CI:

```bash
python -m pytest -m "not e2e" --cov --cov-report=term-missing --cov-report=xml:coverage.xml
```

`coverage.xml` se ignora en Git. La ejecución automática del pipeline corresponde al punto E (CI/CD); este punto deja comandos y marcadores listos para que el workflow los invoque.

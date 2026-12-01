# API Clínica Veterinaria — Grupo 7

API REST para administrar estudiantes que atienden en una clínica veterinaria, dueños, sus mascotas y las consultas médicas. Está construida con FastAPI, SQLAlchemy, Pydantic, PostgreSQL y Alembic.

## Modelo de datos

~~~mermaid
erDiagram
    DUENOS ||--o{ MASCOTAS : tiene
    MASCOTAS ||--o{ CONSULTAS : recibe
    ESTUDIANTES ||--o{ CONSULTAS : atiende
    ROL ||--o{ USUARIOS : asigna
    USUARIOS ||--o{ SESIONES_DE_USUARIO : inicia
    USUARIOS ||--o{ PASSWORD_RESET_TOKENS : solicita

    DUENOS {
        int id PK
        string rut UK
        string nombre_completo
        string telefono
        string direccion
    }

    MASCOTAS {
        int id PK
        string nombre
        string especie
        string raza
        float peso_kg
        int dueno_id FK
    }

    ESTUDIANTES {
        int id PK
        string rut UK
        string nombre_completo
        string correo UK
        int anio_ingreso
    }

    CONSULTAS {
        int id PK
        datetime fecha_hora
        string motivo
        string diagnostico
        string estado
        int mascota_id FK
        int estudiante_id FK
    }

    ROL {
        int id PK
        string name UK
        string description
    }

    USUARIOS {
        int id PK
        string email UK
        string hashed_password
        string full_name
        boolean is_active
        int role_id FK
        int token_version
        int failed_attempts
        datetime locked_until
        datetime created_at
    }

    SESIONES_DE_USUARIO {
        int id PK
        int user_id FK
        string family_id
        string refresh_token UK
        datetime expires_at
        datetime used_at
        boolean is_revoked
        datetime created_at
    }

    PASSWORD_RESET_TOKENS {
        int id PK
        string jti UK
        int usuario_id FK
        datetime created_at
        datetime expires_at
        datetime used_at
    }
~~~

Cada mascota pertenece a un dueño. Una mascota puede tener varias consultas; cada consulta vincula una mascota con el estudiante que la atiende.

## Organización del proyecto

- presentation/routers: rutas HTTP, parámetros y códigos de estado.
- presentation/schemas/dtos: validación de entrada y salida con Pydantic.
- application/services: espacio para lógica de aplicación adicional.
- domain: espacio para reglas del dominio.
- infrastructure/models: entidades y relaciones SQLAlchemy.
- infrastructure/database.py: conexión y sesiones de base de datos.
- infrastructure/seeders: datos de ejemplo.
- migrations: cambios versionados del esquema mediante Alembic.
- app/main.py: crea la aplicación, registra los routers y normaliza errores.

## Reglas del negocio

1. Una consulta nueva debe programarse para una fecha y hora futuras.
2. Una consulta nueva comienza como pendiente. Solo puede cambiar de pendiente a realizada o cancelada; no se permite retroceder ni cambiar entre estados terminales.
3. Para agendar una consulta, deben existir la mascota y el estudiante relacionados, y el año de ingreso del estudiante debe estar entre 2010 y el año actual.
4. La mascota debe referenciar a un dueño existente.

## Instalación y ejecución

Requisitos: Python 3.10 o superior y Docker Desktop.

1. En la raíz del repositorio, crear y activar un entorno virtual (opcional pero recomendado):

   ~~~bash
   python -m venv .venv
   # Windows PowerShell
   .\.venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   ~~~

2. Instalar las dependencias:

   ~~~bash
   pip install -r requirements.txt
   ~~~

3. Crear .env copiando .env.example. El valor incluido corresponde a la configuración de docker-compose.yml:

   ~~~env
   DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5433/veterinaria
   ~~~

4. Construir e iniciar la base de datos y la API. Al arrancar, el contenedor de la API espera a que PostgreSQL esté listo y aplica las migraciones:

   ~~~bash
   docker compose up --build -d
   ~~~

5. Cargar los datos de demostración (se omite la carga si alguna de las tablas ya tiene registros):

   ~~~bash
   docker compose exec api python -c "from infrastructure.database import SessionLocal; from infrastructure.seeders.seeder import cargar_datos_iniciales; db = SessionLocal(); cargar_datos_iniciales(db); db.close()"
   ~~~

6. Los servicios locales quedan disponibles en:

- **Documentación interactiva (Swagger):** http://127.0.0.1:8000/docs
- **Estado del servicio (Healthcheck):** http://127.0.0.1:8000/health
- **Visualizador de base de datos (Adminer):** http://127.0.0.1:8080 (Sistema: PostgreSQL, Servidor: db, Usuario: postgres, Contraseña: postgres, Base de datos: veterinaria)

   Para detener los contenedores conservando los datos en el volumen postgres_data: docker compose down.

## Endpoints

Todos los recursos CRUD usan el prefijo /api/v1.

| Recurso | Rutas |
|---|---|
| Estudiantes | GET/POST /students, GET/PUT/DELETE /students/{id} |
| Dueños | GET/POST /owners, GET/PUT/DELETE /owners/{id} |
| Mascotas | GET/POST /pets, GET/PUT/DELETE /pets/{id} |
| Consultas | GET/POST /consultations, GET/PATCH/DELETE /consultations/{id} |

Las colecciones devuelven items, total, skip y limit. Las mascotas permiten filtrar por especie o texto (q), ordenar por id, nombre, especie, raza o peso_kg, y paginar con limit y skip. Ejemplo:

~~~text
GET /api/v1/pets?especie=Perro&sort_by=peso_kg&order=desc&limit=10&skip=0
~~~

Los errores usan la estructura {"error":{"code":"...","message":"...","details":...}}. Los errores de validación responden 422, reglas de negocio 400, referencias inexistentes 404 y conflictos de integridad 409.

## Pruebas

Instala las dependencias con `pip install -r requirements.txt`. La suite se divide en pruebas unitarias, integración y HTTP E2E:

```bash
python -m pytest -m unit -v
python -m pytest -m integration -v
python -m pytest -m "not e2e" --cov --cov-report=term-missing
ruff check .
ruff format --check tests/unit/test_business_rules.py tests/integration tests/e2e
```

Las pruebas de integración crean una SQLite temporal, aplican todas las migraciones Alembic y verifican registro, autenticación, rotación y reutilización de refresh, permisos y recuperación de contraseña. Las pruebas E2E llaman por HTTP a una instancia levantada y pueden modificar sus datos; ejecútalas solo con una base desechable y tras configurar `E2E_API_URL`, `E2E_ALLOW_MUTATION=1`, `E2E_ADMIN_EMAIL` y `E2E_ADMIN_PASSWORD`. El servidor E2E debe permitir el origen de `E2E_API_URL` y usar `RESET_DELIVERY=json`.

```bash
# El servidor debe estar activo y apuntar a una base de datos desechable.
# PowerShell:
$env:E2E_API_URL = "http://127.0.0.1:8000"
$env:E2E_ALLOW_MUTATION = "1"
$env:E2E_ADMIN_EMAIL = "admin@example.com"
$env:E2E_ADMIN_PASSWORD = "<contraseña del admin E2E>"
$env:RESET_DELIVERY = "json"
python -m pytest -m e2e -v
```

La suite local no necesita Docker. El reporte de cobertura está configurado para fallar si la cobertura de las capas de aplicación es inferior al 85%; el entorno E2E no forma parte del comando local de cobertura. Más detalles: [`docs/testing.md`](docs/testing.md).
Las pruebas de integración se ejecutan contra PostgreSQL (aplicando migraciones con Alembic) y exigen al menos un 85% de cobertura sobre app, application, domain, infrastructure y presentation:

~~~bash
alembic upgrade head
pytest -v --cov=app --cov=application --cov=domain --cov=infrastructure --cov=presentation --cov-report=term-missing --cov-fail-under=85
~~~

Asegúrate de tener configurado DATABASE_URL apuntando a tu instancia de PostgreSQL (por ejemplo, postgresql+psycopg2://postgres:postgres@localhost:5432/veterinaria_test o el puerto expuesto en tu entorno).

## Migraciones

~~~bash
alembic upgrade head       # aplicar migraciones
alembic current            # revisar versión aplicada
alembic revision --autogenerate -m "descripcion"  # generar una nueva revisión
~~~

## Integración y Despliegue Continuo (CI/CD)

El repositorio cuenta con dos flujos automatizados en .github/workflows/:

1. **server-build.yml (CI + Construcción de imagen):** se ejecuta en cada push y pull_request hacia main. Levanta el servicio postgres:15, valida formato (black), linting (ruff), aplica migraciones (alembic upgrade head) y ejecuta la suite de pruebas con pytest exigiendo un mínimo del 85% de cobertura sobre app, application, domain, infrastructure y presentation (--cov-fail-under=85), bloqueando el avance si alguna verificación falla. Si las validaciones pasan en main, construye la imagen Docker y la publica en GitHub Container Registry (ghcr.io).
2. **deploy.yml (Despliegue continuo en Kuberus UCT):** al completarse exitosamente Build server image en main, dispara el reinicio controlado de la aplicación en el clúster Kubero UCT mediante KUBERO_TOKEN.

## Despliegue en Producción (Kuberus UCT)

> **Seguridad en producción:** nunca uses valores de ejemplo o por defecto para JWT_SECRET. Configura un JWT_SECRET robusto y único en el entorno de producción y asegúrate de definir COOKIE_SECURE=true sobre HTTPS.

La aplicación se encuentra desplegada en el clúster de la universidad bajo el pipeline grupo7backends3 (entorno Producción):

- **URL base (HTTPS):** https://apibackends.inf.uct.cl
- **Documentación OpenAPI:** https://apibackends.inf.uct.cl/docs
- **Endpoint de salud:** https://apibackends.inf.uct.cl/health
- **Endpoints CRUD:** https://apibackends.inf.uct.cl/api/v1/students, /owners, /pets, /consultations

### Procedimiento de verificación y reversión (Rollback)

- **Verificación:** comprobar estado verde en el mapa de aplicación de Kubero (api y complemento PostgreSQL en estado Listo) y respuesta 200 OK en /health y /docs.
- **Reversión:** en caso de detectar un error tras un despliegue, ingresar al panel de **Kubero UCT -> Pipelines -> grupo7backends3 -> api -> ACCIONES / Compilaciones**, seleccionar la revisión o imagen estable anterior en ghcr.io y ejecutar el redespliegue, o revertir el commit problemático en main para disparar automáticamente el pipeline con la versión anterior.

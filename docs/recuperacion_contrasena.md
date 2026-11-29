# Recuperación de contraseña (Integrante C)

## Endpoints

| Método y ruta | Descripción | Respuestas |
|---|---|---|
| `POST /api/v1/auth/password-reset/request` | Solicita un enlace. Cuerpo: `{"correo": "..."}` | `202` siempre con el mismo mensaje, exista o no la cuenta; `429` si se supera el límite; `422` si el correo no es válido |
| `POST /api/v1/auth/password-reset/confirm` | Restablece la clave. Cuerpo: `{"token": "...", "nueva_password": "..."}` | `200` éxito; `400` token inválido, vencido, usado o clave que no cumple la política; `429` límite de intentos |

## Cómo funciona el token

- Es un JWT firmado (HS256) con `JWT_SECRET`, con los claims `sub` (usuario), `purpose=password_reset`, `iat`, `exp`, `iss` y `jti` (identificador único).
- Vence a los `RESET_TOKEN_TTL_MINUTES` minutos (15 por defecto).
- Cada token emitido se registra en la BD. Al pedir un enlace nuevo, los anteriores pendientes quedan invalidados: solo sirve el último.
- Un access token no sirve como token de recuperación (le falta `purpose`) y un token de recuperación no sirve como access token (le falta `type` y `version`).
- La clave nueva usa la misma política y el mismo hashing (Argon2id, 12 a 128 caracteres) que el registro.
- Si la clave nueva no cumple la política, el token **no** se consume: se puede reintentar con el mismo enlace.

## Uso único y cambio de cuenta

- El token se consume con un `UPDATE ... WHERE used_at IS NULL` atómico: dos usos simultáneos no pueden tener éxito ambos.
- El usuario sale solo del token firmado y de su registro en BD, que deben coincidir. El cliente no envía ningún id de usuario, por lo que no se puede cambiar la clave de otra cuenta.

## Qué se invalida al restablecer (una sola transacción)

1. El token usado y los demás enlaces de recuperación pendientes del usuario.
2. Los access JWT anteriores: se incrementa `Usuario.token_version` en 1 y `get_current_user` rechaza los JWT con otra versión.
3. Los refresh: `is_revoked=True` en todas las sesiones del usuario.

Todo se confirma con un único `commit`; si algo falla se hace `rollback` y no queda nada a medias.

## Canal de entrega del enlace

Se elige con `RESET_DELIVERY`:

| Valor | Comportamiento | Uso |
|---|---|---|
| `console` (por defecto) | El enlace se guarda en una bandeja en memoria y se registra solo un aviso en el log, sin el token. No se envía correo. | Desarrollo |
| `json` | Igual que `console`, y además la respuesta de `/request` incluye `reset_link`. | Solo demostración y pruebas E2E controladas. **Nunca en producción.** |
| `smtp` | Envío real por correo con `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` y `SMTP_FROM`. | Producción |

El enlace tiene la forma `RESET_URL_BASE?token=<jwt>`.

### Variables de entorno

| Variable | Defecto | Descripción |
|---|---|---|
| `JWT_SECRET` | (obligatoria) | Firma de los JWT. Mínimo 32 bytes. |
| `RESET_TOKEN_TTL_MINUTES` | 15 | Vigencia del enlace |
| `RESET_MAX_ATTEMPTS` | 5 | Intentos por ventana |
| `RESET_WINDOW_SECONDS` | 900 | Duración de la ventana |
| `RESET_URL_BASE` | `http://localhost:8000/reset-password` | Base del enlace |
| `RESET_DELIVERY` | `console` | `console`, `json` o `smtp` |

## Límite de intentos

Ventana deslizante en memoria: máximo 5 intentos cada 15 minutos por correo y por IP en `/request`, y por IP en `/confirm`. El límite se aplica exista o no la cuenta, para no revelar qué correos están registrados. **Opera en memoria por proceso**: con varias réplicas o varios workers cada uno cuenta por separado.

## Demostración segura (modo JSON)

Pensada para PowerShell, con la API levantada con `RESET_DELIVERY=json` y una cuenta ya creada con el registro de B (ver la ruta exacta en `/docs`).

```powershell
$base = "http://localhost:8000/api/v1"

# 1) Solicitar el enlace (la respuesta trae reset_link solo en modo json)
$r = Invoke-RestMethod -Method Post "$base/auth/password-reset/request" `
     -ContentType "application/json" -Body '{"correo":"demo@example.com"}'
$token = ($r.reset_link -split "token=")[1]

# 2) Restablecer
Invoke-RestMethod -Method Post "$base/auth/password-reset/confirm" `
     -ContentType "application/json" `
     -Body (@{token=$token; nueva_password="NuevaClave-Segura-123"} | ConvertTo-Json)

# 3) Segundo uso del mismo token: debe responder 400
try { Invoke-RestMethod -Method Post "$base/auth/password-reset/confirm" `
     -ContentType "application/json" `
     -Body (@{token=$token; nueva_password="OtraClave-Segura-456"} | ConvertTo-Json) }
catch { $_.Exception.Response.StatusCode.value__ }
```

Después comprobar con los endpoints de B: login con la clave anterior (rechazado), login con la nueva (aceptado), access token anterior (401) y refresh anterior (rechazado).

**Para las evidencias:** no capturar el token completo ni `JWT_SECRET`, ocultar contraseñas y no dejar `RESET_DELIVERY=json` en el despliegue.

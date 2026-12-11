# Backend – API de solicitudes UDI

FastAPI + SQLAlchemy sobre la base PostgreSQL de `../docker-compose.yml`.

## Arrancar

1. Enciende Docker Desktop y la base de datos (desde la carpeta raíz del proyecto): `docker compose up -d`
2. Desde esta carpeta, inicia la API:

```
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

3. Abre http://localhost:8000/docs para probar los endpoints.

Para entrar, usa `POST /auth/dev-login` con el correo de un usuario de prueba
(por ejemplo `prueba.alumno1@alumno.ipn.mx` o `prueba.prestamos@ipn.mx`),
copia el `access_token` y pégalo en el botón **Authorize**.

## Asistente

Requiere `GEMINI_API_KEY` en `.env` (Google AI Studio). Flujo en `/docs`:
`POST /conversaciones` → `POST /conversaciones/{id}/mensajes` → `POST /conversaciones/{id}/evidencias` → responder «sí».
La capa gratuita permite unos 15 mensajes por minuto por modelo; al agotarse se usa el modelo de respaldo.

## Pruebas

```
.\.venv\Scripts\python.exe -m pytest
```

Corren contra la base de Docker dentro de una transacción que se revierte,
así que no dejan datos.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `app/main.py` | Aplicación y registro de rutas |
| `app/config.py` | Configuración desde `.env` |
| `app/models.py` | Mapeo de las tablas de `db/01_esquema.sql` |
| `app/schemas.py` | Formatos de entrada y salida de la API |
| `app/security.py` | Tokens JWT y control de acceso por rol |
| `app/services/tickets.py` | Reglas de negocio: validación de datos, área responsable, ciclo de estados |
| `app/ia/clasificador.py` | Clasificador propio (BETO en ONNX): segunda opinión y respaldo de Gemini; ver `../ia` |
| `app/ia/interprete.py` | Conexión con Gemini: interpreta mensajes y responde con la base de conocimiento |
| `app/services/asistente.py` | Motor del asistente: decide qué preguntar, muestra el resumen y crea el ticket |
| `app/services/evidencias.py` | Validación y almacenamiento privado de archivos |
| `app/services/conocimiento.py` | Administración de la base de conocimiento y sus reglas |
| `app/services/usuarios.py` | Pre-registro de personal, roles y áreas |
| `app/services/notificaciones.py` | Correos al solicitante (Mailpit en desarrollo: http://localhost:8025) |
| `app/services/metricas.py` | Indicadores del panel (`GET /metricas`) |
| `app/services/google_sso.py` | Inicio de sesión con Google (`POST /auth/google`, requiere `GOOGLE_CLIENT_ID`) |
| `app/routers/` | Endpoints de autenticación, servicios, tickets, conversaciones y administración (`/admin`) |
| `tests/` | Pruebas de la API |

## Instalación desde cero

```
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
```

Después, cambia `JWT_SECRET` en `.env` por una cadena aleatoria.

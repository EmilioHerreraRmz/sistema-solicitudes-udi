# Sistema inteligente de solicitudes de la UDI (ESCOM-IPN)

[![Pruebas](https://github.com/EmilioHerreraRmz/sistema-solicitudes-udi/actions/workflows/pruebas.yml/badge.svg)](https://github.com/EmilioHerreraRmz/sistema-solicitudes-udi/actions/workflows/pruebas.yml)

Trabajo Terminal **27-1-0015** — Escuela Superior de Cómputo, IPN.

Plataforma web en la que alumnos y docentes describen su problema **en lenguaje natural** a un asistente conversacional. El asistente identifica el servicio que necesitan, pide solo los datos que faltan, valida las evidencias y genera un **ticket estructurado** que el personal de la Unidad de Informática atiende desde un tablero.

> **In English:** A full-stack help-desk system for a university IT unit. Students describe their problem in plain Spanish to a chat assistant, which identifies the service, asks only for missing data, validates attachments and creates a structured ticket. Built with FastAPI, PostgreSQL and React/TypeScript. Uses Gemini for language understanding, plus two fine-tuned BETO (Spanish BERT) models exported to ONNX/int8 for intent classification and entity extraction, which act as a second opinion and as an offline fallback. Includes 154 automated backend tests.

![Demostración: la alumna describe en una frase lo que necesita, el asistente extrae los datos, pide la credencial y registra la solicitud](documento/figuras/demo_asistente.gif)

<sub>Una sola frase basta: el asistente identifica el servicio, extrae asignatura, docente, fecha y horario, pide la credencial y registra la solicitud. (Datos y credencial ficticios.)</sub>

## Servicios cubiertos (prueba de concepto)

| Servicio | Datos que extrae el asistente | Evidencia |
| --- | --- | --- |
| Cuentas de correo institucional | Boleta/empleado, tipo de trámite, correo alterno, teléfono | Credencial IPN o INE |
| Préstamo de laptops | Asignatura, docente, fecha y horario | Credencial IPN vigente |
| Soporte técnico / redes | Ubicación, equipo/IP, tipo de falla | Captura del error |

## Arquitectura

<p align="center"><img src="documento/figuras/fig_5_02_contenedores.svg" alt="Diagrama de contenedores" width="760"></p>

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4. Responsivo (móvil y escritorio).
- **Backend:** FastAPI, SQLAlchemy 2, PostgreSQL 16, JWT, inicio de sesión con Google (SSO).
- **IA:**
  - **Gemini** interpreta los mensajes y responde con la base de conocimiento.
  - **BETO** (BERT en español) ajustado como **clasificador de intención** y como **extractor de entidades (NER)**, exportado a **ONNX** y cuantizado a int8 para correr en CPU. Sirve de segunda opinión y de respaldo cuando Gemini no está disponible (modo básico).
- **Infraestructura local:** Docker Compose (PostgreSQL y Mailpit para las notificaciones por correo).

## Resultados del clasificador de intención

Sobre un conjunto de prueba difícil (frases cortas, con jerga y ambiguas):

| Modelo | Exactitud | Latencia CPU |
| --- | --- | --- |
| TF-IDF + regresión logística | 81.6 % | ~2 ms |
| BETO (int8, ONNX) | 86.8 % | ~6 ms |
| Gemini | 94.7 % | ~750 ms |

El extractor de datos BETO alcanza un F1 de 0.979 en la prueba general, frente a 0.845 de las reglas escritas a mano y 0.896 de Gemini. Detalles, calibración y la comparación completa en [`ia/`](ia/README.md).

## Decisiones técnicas

- **Gemini como intérprete principal, BETO como respaldo.** BETO no supera a Gemini en exactitud, pero responde en milisegundos y sin internet. Si Gemini no está disponible (cuota agotada, caída o sin conexión), el asistente sigue funcionando en un modo básico con los modelos propios.
- **Desconfiar de la confianza del modelo.** En la prueba difícil, BETO acierta el 86.8 % de las veces, pero reporta una confianza media del 99.3 %. Por eso solo se usa como segunda opinión: si contradice a Gemini con confianza alta, el asistente pregunta al usuario en lugar de adivinar.
- **Cuantización a int8.** El clasificador pasa de 440 MB a 111 MB y su latencia baja a la mitad (de 11 a 6 ms) sin perder exactitud, lo que permite correrlo en CPU dentro del mismo servidor de la API.
- **Privacidad ante el modelo externo.** Antes de cada llamada a Gemini, los correos, boletas, teléfonos y nombres se sustituyen por marcadores (`[correo 1]`) y se restituyen al recibir la respuesta; esos datos no salen del servidor.
- **Datos de entrenamiento sintéticos con prueba realista.** El conjunto de entrenamiento se generó con Gemini, por lo que la prueba sintética no distingue entre modelos (todos ~99 %). Para compararlos de verdad se escribió a mano un conjunto difícil, con jerga, frases cortas y casos ambiguos.
- **Pruebas automatizadas.** 154 pruebas de la API con pytest corren contra PostgreSQL real dentro de una transacción que se revierte, así que no dejan datos.

## Funcionalidades

- Asistente conversacional que llena la solicitud a partir de mensajes libres y confirma un resumen antes de crear el ticket.
- Ciclo de vida del ticket en 5 estados con asignación por área.
- Roles: solicitante, personal operativo y administrador.
- Administración de la base de conocimiento (servicios, campos y reglas) sin tocar código.
- Panel de métricas, notificaciones por correo y almacenamiento privado de evidencias.

| Tablero del personal | Métricas |
| --- | --- |
| ![Tablero](documento/figuras/capturas/cap_tablero.png) | ![Métricas](documento/figuras/capturas/cap_metricas.png) |

## Estructura

| Carpeta | Contenido |
| --- | --- |
| [`backend/`](backend/README.md) | API FastAPI, reglas de negocio, integración con Gemini y modelos ONNX, 154 pruebas con pytest |
| [`frontend/`](frontend/README.md) | Aplicación React |
| [`ia/`](ia/README.md) | Generación de datos, entrenamiento y evaluación de los modelos BETO |
| `db/` | Esquema, catálogos y datos de prueba de PostgreSQL |
| `documento/figuras/` | Diagramas de diseño y capturas |

## Ejecutar en local

Requisitos: Docker Desktop, Python 3.12 y Node.js.

```powershell
docker compose up -d                      # PostgreSQL + Mailpit
.\descargar_modelos.ps1                   # modelos BETO del Release (~220 MB)
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env                    # agrega GEMINI_API_KEY y un JWT_SECRET
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

```powershell
cd frontend
npm install
npm run dev                               # http://localhost:5173
```

En Windows también puedes usar `Abrir TTR.cmd`, que levanta todo de una vez.

> **Modelos:** los archivos ONNX de BETO (~110 MB cada uno) superan el límite de GitHub para el repositorio, así que se publican en el [Release `modelos-v1`](https://github.com/EmilioHerreraRmz/sistema-solicitudes-udi/releases/tag/modelos-v1). `descargar_modelos.ps1` los baja y verifica su suma SHA-256. Sin ellos, el asistente funciona solo con Gemini. Para entrenarlos desde cero, ver [`ia/`](ia/README.md).

## Autor

**Emilio Alejandro Herrera Ramírez** — [@EmilioHerreraRmz](https://github.com/EmilioHerreraRmz)

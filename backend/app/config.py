from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Carpeta backend/: las rutas relativas se resuelven desde aquí, no desde donde se ejecute el servidor
RAIZ = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Configuración leída de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=RAIZ / ".env", env_file_encoding="utf-8")

    database_url: str = "postgresql+psycopg://udi:udi_local_dev@localhost:5432/udi_solicitudes"

    jwt_secret: str = "cambiar-en-env"
    jwt_algoritmo: str = "HS256"
    jwt_minutos: int = 480

    # Inicio de sesión simulado (sin Google). Solo para desarrollo local.
    dev_login: bool = True

    # Client ID de OAuth de Google Cloud para el inicio de sesión (RF-01)
    google_client_id: str = ""

    # Asistente (Google AI Studio). Solo se envía el texto de la conversación (RNF-02).
    gemini_api_key: str = ""
    gemini_modelo: str = "gemini-3.5-flash-lite"
    # Se usan en orden cuando el principal agota su cuota gratuita
    gemini_modelos_respaldo: list[str] = ["gemini-3.1-flash-lite"]
    gemini_timeout_s: int = 10  # por modelo (mínimo que acepta la API de Gemini); si no responde, se pasa al respaldo

    # Clasificador de intención propio (BETO en ONNX, ver ../ia)
    clasificador_activo: bool = True
    clasificador_dir: str = "modelos/intencion"
    clasificador_umbral: float = 0.80

    # Extractor de datos propio (BETO para reconocer entidades, en ONNX, ver ../ia)
    extractor_activo: bool = True
    extractor_dir: str = "modelos/extractor"

    # Versión vigente del aviso de privacidad (RNF-02). Al cambiar el texto en el frontend se
    # actualiza aquí, y a cada persona se le vuelve a mostrar en su siguiente ingreso.
    aviso_privacidad_version: str = "2026-10"

    # Solicitudes abiertas permitidas por usuario y servicio (0 = sin límite)
    max_abiertas_por_servicio: int = 1

    # Carpeta privada para las evidencias (RF-07)
    almacen_dir: str = "almacen"

    # Notificaciones por correo (RF-13). En desarrollo, Mailpit de docker-compose.
    notificaciones: bool = True
    smtp_host: str = "localhost"
    smtp_puerto: int = 1025
    smtp_usuario: str = ""
    smtp_contrasena: str = ""
    smtp_tls: bool = False
    correo_remitente: str = "Asistente UDI ESCOM <notificaciones@udi.local>"

    # Origen del frontend en desarrollo
    cors_origenes: list[str] = ["http://localhost:5173"]


    @model_validator(mode="after")
    def _rutas_absolutas(self):
        for campo in ("almacen_dir", "clasificador_dir", "extractor_dir"):
            ruta = Path(getattr(self, campo))
            if not ruta.is_absolute():
                setattr(self, campo, str(RAIZ / ruta))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

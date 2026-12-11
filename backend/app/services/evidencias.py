"""Carga y validación de evidencias (RF-07, RNF-02).

Los archivos se guardan con un nombre aleatorio en una carpeta privada que el
servidor no publica; solo se descargan a través de la API con permisos.
"""

import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Conversacion, Evidencia, RequisitoEvidencia
from app.services.tickets import ReglaNegocioError

MIME = {"pdf": "application/pdf", "jpg": "image/jpeg", "png": "image/png"}
EXTENSIONES = {"pdf": "pdf", "jpg": "jpg", "jpeg": "jpg", "png": "png"}

# Primeros bytes de cada formato: evita aceptar un archivo con la extensión cambiada
FIRMAS = {"pdf": (b"%PDF",), "jpg": (b"\xff\xd8\xff",), "png": (b"\x89PNG\r\n\x1a\n",)}


def carpeta() -> Path:
    ruta = Path(get_settings().almacen_dir) / "evidencias"
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def ruta_absoluta(evidencia: Evidencia) -> Path:
    return Path(get_settings().almacen_dir) / evidencia.ruta


def _elegir_requisito(db: Session, conv: Conversacion, requisito_id: int | None) -> RequisitoEvidencia:
    if conv.servicio_id is None:
        raise ReglaNegocioError("Primero indica qué servicio necesitas para saber qué documento adjuntar")

    requisitos = db.scalars(
        select(RequisitoEvidencia).where(RequisitoEvidencia.servicio_id == conv.servicio_id).order_by(
            RequisitoEvidencia.obligatorio.desc(), RequisitoEvidencia.id
        )
    ).all()
    if not requisitos:
        raise ReglaNegocioError("Este servicio no requiere documentos")

    if requisito_id is not None:
        elegido = next((r for r in requisitos if r.id == requisito_id), None)
        if elegido is None:
            raise ReglaNegocioError("El documento indicado no corresponde a este servicio")
        return elegido

    # Sin indicación: el primer requisito que aún no tiene archivo
    cubiertos = {e.requisito_id for e in conv.evidencias}
    return next((r for r in requisitos if r.id not in cubiertos), requisitos[0])


def guardar_evidencia(
    db: Session, conv: Conversacion, nombre_archivo: str, contenido: bytes, requisito_id: int | None = None
) -> Evidencia:
    requisito = _elegir_requisito(db, conv, requisito_id)

    ext = EXTENSIONES.get(Path(nombre_archivo).suffix.lower().lstrip("."))
    permitidos = ", ".join(f.upper() for f in requisito.formatos)
    if ext is None or ext not in requisito.formatos:
        raise ReglaNegocioError(f"{requisito.nombre}: formato no permitido. Usa {permitidos}")
    if len(contenido) == 0:
        raise ReglaNegocioError("El archivo está vacío")
    if not contenido.startswith(FIRMAS[ext]):
        raise ReglaNegocioError(f"El archivo no es un {ext.upper()} válido")
    if len(contenido) > requisito.tamano_max_mb * 1024 * 1024:
        raise ReglaNegocioError(f"{requisito.nombre}: el archivo supera {requisito.tamano_max_mb} MB")

    # Reemplaza un archivo anterior del mismo requisito
    for anterior in [e for e in conv.evidencias if e.requisito_id == requisito.id]:
        ruta_absoluta(anterior).unlink(missing_ok=True)
        db.delete(anterior)
        conv.evidencias.remove(anterior)

    nombre_interno = f"{uuid.uuid4().hex}.{ext}"
    (carpeta() / nombre_interno).write_bytes(contenido)

    evidencia = Evidencia(
        conversacion_id=conv.id,
        requisito_id=requisito.id,
        nombre_archivo=Path(nombre_archivo).name[:255],
        ruta=f"evidencias/{nombre_interno}",
        tipo_mime=MIME[ext],
        tamano_bytes=len(contenido),
    )
    db.add(evidencia)
    conv.evidencias.append(evidencia)
    db.flush()
    return evidencia


def descartar_todas(db: Session, conv: Conversacion) -> None:
    """Elimina los archivos de la conversación, p. ej. cuando el usuario cambia de servicio."""
    for evidencia in list(conv.evidencias):
        ruta_absoluta(evidencia).unlink(missing_ok=True)
        db.delete(evidencia)
        conv.evidencias.remove(evidencia)

from functools import lru_cache

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.ia.clasificador import Clasificador, get_clasificador
from app.ia.extractor import Extractor, get_extractor
from app.ia.interprete import GeminiInterprete, IAError, Interprete
from app.models import Conversacion, Evidencia, Rol, Usuario
from app.schemas import ConversacionOut, MensajeIn
from app.security import usuario_actual
from app.services import asistente
from app.services import evidencias as ev
from app.services import tickets as svc
from app.services.tickets import ReglaNegocioError

router = APIRouter(tags=["Asistente"])

LIMITE_SUBIDA = 10 * 1024 * 1024


@lru_cache
def _gemini() -> GeminiInterprete:
    s = get_settings()
    return GeminiInterprete(s.gemini_api_key, [s.gemini_modelo, *s.gemini_modelos_respaldo], s.gemini_timeout_s)


def get_ia() -> Interprete:
    if not get_settings().gemini_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El asistente no está configurado (falta GEMINI_API_KEY)")
    return _gemini()


def _conversacion_propia(conv_id: int, db: Session, usuario: Usuario) -> Conversacion:
    conv = db.get(Conversacion, conv_id)
    if conv is None or conv.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversación no encontrada")
    return conv


def _activa(conv: Conversacion) -> None:
    if conv.estado != "activa":
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta conversación ya terminó; inicia una nueva")


def _salida(db: Session, conv: Conversacion) -> ConversacionOut:
    db.expire(conv)  # recarga servicio, ticket y mensajes tras los cambios
    return ConversacionOut.desde(conv)


@router.post("/conversaciones", response_model=ConversacionOut, status_code=status.HTTP_201_CREATED)
def iniciar(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    """Abre un chat con el asistente; responde con el saludo (RF-03)."""
    try:
        conv = asistente.iniciar(db, usuario)
    except ReglaNegocioError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    return _salida(db, conv)


@router.get("/conversaciones/{conv_id}", response_model=ConversacionOut)
def ver(conv_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    return _salida(db, _conversacion_propia(conv_id, db, usuario))


@router.post("/conversaciones/{conv_id}/mensajes", response_model=ConversacionOut)
def enviar_mensaje(
    conv_id: int,
    datos: MensajeIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_actual),
    ia: Interprete = Depends(get_ia),
    clasificador: Clasificador | None = Depends(get_clasificador),
    extractor: Extractor | None = Depends(get_extractor),
):
    """Envía un mensaje; la respuesta incluye la contestación del asistente y, si se creó, el folio."""
    conv = _conversacion_propia(conv_id, db, usuario)
    _activa(conv)
    try:
        asistente.procesar_mensaje(db, conv, usuario, datos.texto.strip(), ia, clasificador, extractor)
    except IAError:
        db.rollback()
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "El asistente no está disponible en este momento. Intenta de nuevo."
        )
    return _salida(db, conv)


@router.post("/conversaciones/{conv_id}/evidencias", response_model=ConversacionOut, status_code=status.HTTP_201_CREATED)
async def subir_evidencia(
    conv_id: int,
    archivo: UploadFile = File(...),
    requisito_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_actual),
):
    """Adjunta un documento durante el chat (RF-07): PDF, JPG o PNG según el servicio."""
    conv = _conversacion_propia(conv_id, db, usuario)
    _activa(conv)
    contenido = await archivo.read(LIMITE_SUBIDA + 1)
    if len(contenido) > LIMITE_SUBIDA:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "El archivo supera 10 MB")
    try:
        evidencia = ev.guardar_evidencia(db, conv, archivo.filename or "archivo", contenido, requisito_id)
    except ReglaNegocioError as e:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    asistente.tras_evidencia(db, conv, evidencia)
    return _salida(db, conv)


@router.get("/evidencias/{evidencia_id}/archivo", response_class=FileResponse)
def descargar_evidencia(evidencia_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    """Descarga con permisos: el dueño, el personal del área del ticket o el administrador (RNF-02)."""
    evidencia = db.get(Evidencia, evidencia_id)
    permitido = False
    if evidencia is not None:
        conv = db.get(Conversacion, evidencia.conversacion_id)
        if conv.usuario_id == usuario.id or usuario.rol == Rol.administrador:
            permitido = True
        elif conv.ticket is not None and usuario.rol == Rol.personal:
            permitido = svc.puede_ver(usuario, conv.ticket)
    if not permitido:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
    ruta = ev.ruta_absoluta(evidencia)
    if not ruta.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
    return FileResponse(ruta, media_type=evidencia.tipo_mime, filename=evidencia.nombre_archivo)

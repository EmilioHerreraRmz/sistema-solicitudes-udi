from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Area, Comentario, EstadoTicket, Rol, Servicio, Ticket, Usuario
from app.schemas import (
    CambioEstadoIn,
    ComentarioIn,
    ComentarioOut,
    ReasignarAreaIn,
    TicketDetalle,
    TicketIn,
    TicketResumen,
)
from app.security import requiere_rol, usuario_actual
from app.services import tickets as svc
from app.services.tickets import ReglaNegocioError

router = APIRouter(prefix="/tickets", tags=["Tickets"])

solo_personal = requiere_rol(Rol.personal, Rol.administrador)


def _error(e: ReglaNegocioError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))


def _ticket_visible(folio: str, db: Session, usuario: Usuario) -> Ticket:
    ticket = db.scalar(select(Ticket).where(Ticket.folio == folio))
    # 404 también cuando no tiene permiso, para no revelar qué folios existen (RNF-01)
    if ticket is None or not svc.puede_ver(usuario, ticket):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket no encontrado")
    return ticket


def _ticket_atendible(folio: str, db: Session, usuario: Usuario) -> Ticket:
    ticket = _ticket_visible(folio, db, usuario)
    if not svc.puede_atender(usuario, ticket):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el personal del área puede atender este ticket")
    return ticket


# ---------------------------------------------------------------------
# Solicitante
# ---------------------------------------------------------------------

@router.post("", response_model=TicketDetalle, status_code=status.HTTP_201_CREATED)
def crear(datos: TicketIn, db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    """Registra una solicitud estructurada (RF-08).

    En el prototipo final la crea el asistente al confirmar el resumen;
    este endpoint permite probar el flujo sin la IA.
    """
    try:
        return svc.crear_ticket(db, usuario, datos.servicio, datos.descripcion, datos.datos)
    except ReglaNegocioError as e:
        raise _error(e)


@router.get("/mios", response_model=list[TicketResumen])
def mis_tickets(db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    """Solicitudes del usuario, la más reciente primero (RF-09)."""
    q = select(Ticket).where(Ticket.solicitante_id == usuario.id).order_by(Ticket.creado_en.desc())
    return db.scalars(q).all()


# ---------------------------------------------------------------------
# Personal UDI
# ---------------------------------------------------------------------

@router.get("", response_model=list[TicketResumen])
def bandeja(
    estado: EstadoTicket | None = None,
    servicio: str | None = None,
    area: str | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(solo_personal),
):
    """Bandeja de tickets (RF-10): el personal ve solo los de sus áreas, el administrador todos."""
    q = select(Ticket).order_by(Ticket.creado_en)
    if usuario.rol == Rol.personal:
        q = q.where(Ticket.area_id.in_(usuario.area_ids))
    if estado:
        q = q.where(Ticket.estado == estado)
    if servicio:
        q = q.join(Servicio, Servicio.id == Ticket.servicio_id).where(Servicio.clave == servicio)
    if area:
        q = q.join(Area, Area.id == Ticket.area_id).where(Area.clave == area)
    return db.scalars(q).unique().all()


@router.post("/{folio}/tomar", response_model=TicketDetalle)
def tomar(folio: str, db: Session = Depends(get_db), usuario: Usuario = Depends(solo_personal)):
    ticket = _ticket_atendible(folio, db, usuario)
    try:
        return svc.tomar_ticket(db, ticket, usuario)
    except ReglaNegocioError as e:
        raise _error(e)


@router.post("/{folio}/estado", response_model=TicketDetalle)
def cambiar_estado(
    folio: str, datos: CambioEstadoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(solo_personal)
):
    """Cambio de estado con registro en el historial (RF-11)."""
    ticket = _ticket_atendible(folio, db, usuario)
    try:
        return svc.cambiar_estado(db, ticket, datos.estado, usuario, datos.nota)
    except ReglaNegocioError as e:
        raise _error(e)


@router.post("/{folio}/area", response_model=TicketDetalle)
def reasignar_area(
    folio: str, datos: ReasignarAreaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(solo_personal)
):
    ticket = _ticket_atendible(folio, db, usuario)
    try:
        return svc.reasignar_area(db, ticket, datos.area, usuario, datos.nota)
    except ReglaNegocioError as e:
        raise _error(e)


# ---------------------------------------------------------------------
# Ambos
# ---------------------------------------------------------------------

@router.get("/{folio}", response_model=TicketDetalle)
def detalle(folio: str, db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    return _ticket_visible(folio, db, usuario)


@router.post("/{folio}/comentarios", response_model=ComentarioOut, status_code=status.HTTP_201_CREATED)
def comentar(folio: str, datos: ComentarioIn, db: Session = Depends(get_db), usuario: Usuario = Depends(usuario_actual)):
    ticket = _ticket_visible(folio, db, usuario)
    comentario = Comentario(ticket_id=ticket.id, autor_id=usuario.id, texto=datos.texto.strip())
    db.add(comentario)
    db.commit()
    db.refresh(comentario)
    return comentario

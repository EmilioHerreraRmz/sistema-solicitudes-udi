"""Reglas de negocio de los tickets (RF-05, RF-08, RF-11).

Las usan los endpoints REST y, más adelante, el asistente conversacional,
para que un ticket se valide igual sin importar cómo se creó.
"""

import re
from datetime import date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.services import notificaciones
from app.models import (
    Area,
    CampoServicio,
    EstadoTicket,
    HistorialEstado,
    Rol,
    Servicio,
    Ticket,
    Usuario,
)

E = EstadoTicket

# Ciclo de vida acordado con la UDI. Cancelada es posible desde cualquier estado abierto.
TRANSICIONES: dict[EstadoTicket, set[EstadoTicket]] = {
    E.recibida: {E.en_revision, E.cancelada},
    E.en_revision: {E.en_proceso, E.cancelada},
    E.en_proceso: {E.concluida, E.cancelada},
    E.concluida: set(),
    E.cancelada: set(),
}
ESTADOS_FINALES = {E.concluida, E.cancelada}

_HORA = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")


class ReglaNegocioError(Exception):
    """Error de validación que se muestra tal cual al usuario."""


# ---------------------------------------------------------------------
# Validación de datos por servicio
# ---------------------------------------------------------------------

def _valor_vacio(valor: Any) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def validar_campo(campo: CampoServicio, valor: Any) -> Any:
    """Valida y normaliza el valor de un campo según su tipo."""
    etiqueta = campo.etiqueta
    match campo.tipo:
        case "texto":
            if not isinstance(valor, str):
                raise ReglaNegocioError(f"{etiqueta}: debe ser texto")
            return valor.strip()
        case "numero":
            if isinstance(valor, bool) or not isinstance(valor, int | float):
                raise ReglaNegocioError(f"{etiqueta}: debe ser un número")
            return valor
        case "fecha":
            try:
                return date.fromisoformat(str(valor)).isoformat()
            except ValueError:
                raise ReglaNegocioError(f"{etiqueta}: usa el formato AAAA-MM-DD")
        case "hora":
            if not isinstance(valor, str) or not _HORA.match(valor):
                raise ReglaNegocioError(f"{etiqueta}: usa el formato HH:MM de 24 horas")
            return valor
        case "opcion":
            validos = [o["valor"] for o in campo.opciones or []]
            if valor not in validos:
                raise ReglaNegocioError(f"{etiqueta}: elige una opción válida ({', '.join(validos)})")
            return valor
    raise ReglaNegocioError(f"{etiqueta}: tipo de campo no soportado")


def validar_horario(datos: dict[str, Any]) -> None:
    """RN-19: si la solicitud tiene hora de inicio y de término, la de término debe ser posterior."""
    inicio, fin = datos.get("hora_inicio"), datos.get("hora_fin")
    if inicio and fin and fin <= inicio:  # HH:MM de 24 horas: el orden de las cadenas es el del tiempo
        raise ReglaNegocioError("Hora de término: debe ser posterior a la hora de inicio")


def validar_datos(servicio: Servicio, datos: dict[str, Any]) -> dict[str, Any]:
    """Devuelve los datos normalizados o lanza ReglaNegocioError.

    Rechaza claves desconocidas y exige los campos obligatorios.
    """
    campos = {c.clave: c for c in servicio.campos}

    desconocidos = set(datos) - set(campos)
    if desconocidos:
        raise ReglaNegocioError(f"Datos no reconocidos para este servicio: {', '.join(sorted(desconocidos))}")

    faltantes = [c.etiqueta for c in servicio.campos if c.obligatorio and _valor_vacio(datos.get(c.clave))]
    if faltantes:
        raise ReglaNegocioError(f"Faltan datos obligatorios: {', '.join(faltantes)}")

    normalizados = {
        clave: validar_campo(campos[clave], valor)
        for clave, valor in datos.items()
        if not _valor_vacio(valor)
    }
    validar_horario(normalizados)
    return normalizados


def resolver_area(db: Session, servicio: Servicio, datos: dict[str, Any]) -> Area:
    """Área responsable: la del servicio, o la que indique un campo de opción (p. ej. tipo_falla)."""
    if servicio.area is not None:
        return servicio.area

    for campo in servicio.campos:
        if campo.tipo != "opcion":
            continue
        opcion = next((o for o in campo.opciones or [] if o["valor"] == datos.get(campo.clave)), None)
        if opcion and opcion.get("area"):
            area = db.scalar(select(Area).where(Area.clave == opcion["area"]))
            if area is not None:
                return area

    raise ReglaNegocioError("No se pudo determinar el área responsable de la solicitud")


# ---------------------------------------------------------------------
# Operaciones
# ---------------------------------------------------------------------

def autollenar(servicio: Servicio, usuario: Usuario, datos: dict[str, Any]) -> dict[str, Any]:
    """Completa los campos que se pueden tomar del perfil (p. ej. el correo alterno de quien
    entra con su cuenta personal), sin reemplazar lo que el usuario ya indicó."""
    fuentes = {
        "correo_contacto": None if usuario.acceso_institucional else usuario.correo,
        "correo_institucional": usuario.correo_ipn,
    }
    completos = dict(datos)
    for campo in servicio.campos:
        valor = fuentes.get(campo.autollenado or "")
        if valor and campo.clave not in completos:
            completos[campo.clave] = valor
    return completos


def disponible_para(servicio: Servicio, usuario: Usuario) -> bool:
    return usuario.cuenta_verificada or servicio.permite_cuenta_personal


def ticket_abierto(db: Session, usuario_id: int, servicio_id: int) -> Ticket | None:
    """Solicitud en curso del mismo servicio, si el límite está activo."""
    if get_settings().max_abiertas_por_servicio <= 0:
        return None
    abiertos = db.scalars(
        select(Ticket).where(
            Ticket.solicitante_id == usuario_id,
            Ticket.servicio_id == servicio_id,
            Ticket.estado.not_in(ESTADOS_FINALES),
        ).order_by(Ticket.creado_en)
    ).all()
    return abiertos[0] if len(abiertos) >= get_settings().max_abiertas_por_servicio else None


def crear_ticket(
    db: Session,
    solicitante: Usuario,
    clave_servicio: str,
    descripcion: str,
    datos: dict[str, Any],
    conversacion_id: int | None = None,
) -> Ticket:
    if not solicitante.perfil_completo:
        raise ReglaNegocioError("Completa tu perfil (boleta y teléfono) antes de generar una solicitud")

    servicio = db.scalar(select(Servicio).where(Servicio.clave == clave_servicio, Servicio.activo))
    if servicio is None:
        raise ReglaNegocioError(f"El servicio '{clave_servicio}' no existe o no está disponible")

    if not disponible_para(servicio, solicitante):
        raise ReglaNegocioError(
            f"{servicio.nombre} solo está disponible para cuentas del IPN. Entra con tu correo institucional"
        )
    if (abierto := ticket_abierto(db, solicitante.id, servicio.id)) is not None:
        raise ReglaNegocioError(
            f"Ya tienes una solicitud abierta de {servicio.nombre} ({abierto.folio}); dale seguimiento en «Mis solicitudes»"
        )

    datos_ok = validar_datos(servicio, autollenar(servicio, solicitante, datos))
    area = resolver_area(db, servicio, datos_ok)

    ticket = Ticket(
        solicitante_id=solicitante.id,
        servicio_id=servicio.id,
        area_id=area.id,
        conversacion_id=conversacion_id,
        descripcion=descripcion.strip(),
        datos=datos_ok,
    )
    db.add(ticket)
    db.flush()  # obtiene id y folio generados por la base de datos
    db.add(HistorialEstado(ticket_id=ticket.id, estado_anterior=None, estado_nuevo=E.recibida))
    db.commit()
    db.refresh(ticket)
    notificaciones.ticket_registrado(ticket)
    return ticket


def puede_ver(usuario: Usuario, ticket: Ticket) -> bool:
    if usuario.rol == Rol.administrador:
        return True
    if usuario.rol == Rol.personal:
        return ticket.area_id in usuario.area_ids
    return ticket.solicitante_id == usuario.id


def puede_atender(usuario: Usuario, ticket: Ticket) -> bool:
    if usuario.rol == Rol.administrador:
        return True
    return usuario.rol == Rol.personal and ticket.area_id in usuario.area_ids


def cambiar_estado(
    db: Session, ticket: Ticket, nuevo: EstadoTicket, usuario: Usuario | None, nota: str | None = None
) -> Ticket:
    actual = ticket.estado
    if nuevo not in TRANSICIONES[actual]:
        raise ReglaNegocioError(f"No se puede pasar de '{actual.value}' a '{nuevo.value}'")
    if nuevo == E.cancelada and not (nota and nota.strip()):
        raise ReglaNegocioError("Indica el motivo de la cancelación")

    ticket.estado = nuevo
    ticket.cerrado_en = datetime.now().astimezone() if nuevo in ESTADOS_FINALES else None
    db.add(HistorialEstado(
        ticket_id=ticket.id,
        estado_anterior=actual,
        estado_nuevo=nuevo,
        usuario_id=usuario.id if usuario else None,
        nota=nota,
    ))
    db.commit()
    db.refresh(ticket)
    notificaciones.cambio_de_estado(ticket, nota)
    return ticket


def tomar_ticket(db: Session, ticket: Ticket, usuario: Usuario) -> Ticket:
    """El personal se asigna el ticket; si estaba recibido pasa a En revisión."""
    if ticket.estado in ESTADOS_FINALES:
        raise ReglaNegocioError("El ticket ya está cerrado")
    ticket.asignado_a = usuario.id
    if ticket.estado == E.recibida:
        return cambiar_estado(db, ticket, E.en_revision, usuario, "Ticket tomado para revisión")
    db.commit()
    db.refresh(ticket)
    return ticket


def reasignar_area(db: Session, ticket: Ticket, clave_area: str, usuario: Usuario, nota: str | None) -> Ticket:
    if ticket.estado in ESTADOS_FINALES:
        raise ReglaNegocioError("El ticket ya está cerrado")
    area = db.scalar(select(Area).where(Area.clave == clave_area))
    if area is None:
        raise ReglaNegocioError(f"El área '{clave_area}' no existe")
    if area.id == ticket.area_id:
        raise ReglaNegocioError("El ticket ya pertenece a esa área")

    anterior = ticket.area.nombre
    ticket.area_id = area.id
    ticket.asignado_a = None  # lo toma alguien del área nueva
    # El cambio de área queda en el historial sin cambiar de estado
    db.add(HistorialEstado(
        ticket_id=ticket.id,
        estado_anterior=ticket.estado,
        estado_nuevo=ticket.estado,
        usuario_id=usuario.id,
        nota=f"Reasignado de {anterior} a {area.nombre}" + (f": {nota}" if nota else ""),
    ))
    db.commit()
    db.refresh(ticket)
    return ticket

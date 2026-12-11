"""Notificaciones por correo al solicitante (RF-13).

Se envían en segundo plano después de guardar el cambio: si el servidor de
correo falla, la operación del ticket no se ve afectada y solo queda en el log.
"""

import logging
import smtplib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from email.message import EmailMessage

from app.config import get_settings
from app.models import EstadoTicket, Ticket

log = logging.getLogger(__name__)

NOMBRES_ESTADO = {
    EstadoTicket.recibida: "Recibida",
    EstadoTicket.en_revision: "En revisión",
    EstadoTicket.en_proceso: "En proceso",
    EstadoTicket.concluida: "Concluida",
    EstadoTicket.cancelada: "Cancelada",
}

EXPLICACION = {
    EstadoTicket.recibida: "Tu solicitud quedó registrada y está en espera de ser revisada.",
    EstadoTicket.en_revision: "Una persona de la UDI está revisando tu información y documentos.",
    EstadoTicket.en_proceso: "Tu trámite o soporte ya se está atendiendo.",
    EstadoTicket.concluida: "Tu solicitud fue atendida.",
    EstadoTicket.cancelada: "Tu solicitud fue cancelada.",
}


@dataclass(frozen=True)
class Correo:
    para: str
    asunto: str
    cuerpo: str


def _enviar_smtp(correo: Correo) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.correo_remitente
    msg["To"] = correo.para
    msg["Subject"] = correo.asunto
    msg.set_content(correo.cuerpo)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_puerto, timeout=10) as smtp:
            if s.smtp_tls:
                smtp.starttls()
            if s.smtp_usuario:
                smtp.login(s.smtp_usuario, s.smtp_contrasena)
            smtp.send_message(msg)
    except Exception:
        log.exception("No se pudo enviar la notificación a %s", correo.para)


_hilos = ThreadPoolExecutor(max_workers=2, thread_name_prefix="correo")

# Punto de envío; las pruebas lo sustituyen para capturar los correos
enviar: Callable[[Correo], None] = lambda correo: _hilos.submit(_enviar_smtp, correo)


def _despachar(correo: Correo) -> None:
    if get_settings().notificaciones:
        enviar(correo)


def _pie(ticket: Ticket) -> str:
    return (
        f"\nFolio: {ticket.folio}\n"
        f"Servicio: {ticket.servicio.nombre}\n"
        f"Área: {ticket.area.nombre}\n\n"
        "Puedes consultar el avance en «Mis solicitudes».\n\n"
        "Unidad de Informática - ESCOM IPN\n"
        "Este es un mensaje automático; no respondas a este correo."
    )


def ticket_registrado(ticket: Ticket) -> None:
    _despachar(Correo(
        para=ticket.solicitante.correo,
        asunto=f"Solicitud registrada: {ticket.folio}",
        cuerpo=f"Hola, {ticket.solicitante.nombre}.\n\n{EXPLICACION[EstadoTicket.recibida]}\n{_pie(ticket)}",
    ))


def cambio_de_estado(ticket: Ticket, nota: str | None) -> None:
    estado = NOMBRES_ESTADO[ticket.estado]
    cuerpo = f"Hola, {ticket.solicitante.nombre}.\n\nTu solicitud cambió a: {estado}.\n{EXPLICACION[ticket.estado]}\n"
    if nota:
        cuerpo += f"\nComentario de la UDI: {nota}\n"
    _despachar(Correo(para=ticket.solicitante.correo, asunto=f"{ticket.folio}: {estado}", cuerpo=cuerpo + _pie(ticket)))

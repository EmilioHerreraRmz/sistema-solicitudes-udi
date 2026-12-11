"""Gestión de usuarios, roles y áreas (RF-02).

Los solicitantes se registran solos en su primer inicio de sesión. El personal
y los administradores los pre-registra el administrador por correo, para que
entren ya con su rol.
"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Area, HistorialEstado, Rol, Ticket, Usuario
from app.services.tickets import ESTADOS_FINALES, ReglaNegocioError

DOMINIO_PERSONAL = "@ipn.mx"
DOMINIOS = ("@ipn.mx", "@alumno.ipn.mx")


def _validar_correo(correo: str) -> str:
    correo = correo.strip().lower()
    if not correo.endswith(DOMINIOS):
        raise ReglaNegocioError("Solo se permiten cuentas @ipn.mx o @alumno.ipn.mx")
    return correo


def _areas(db: Session, claves: list[str]) -> list[Area]:
    areas = list(db.scalars(select(Area).where(Area.clave.in_(claves))).all())
    faltantes = set(claves) - {a.clave for a in areas}
    if faltantes:
        raise ReglaNegocioError(f"Áreas inexistentes: {', '.join(sorted(faltantes))}")
    return areas


def _validar_rol(usuario: Usuario, rol: Rol, areas: list[Area]) -> None:
    if rol == Rol.administrador and not usuario.correo.endswith(DOMINIO_PERSONAL):
        raise ReglaNegocioError("El rol de Administrador requiere una cuenta @ipn.mx")
    if rol == Rol.personal and not areas:
        raise ReglaNegocioError("El personal debe pertenecer al menos a un área")


def _administradores_activos(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Usuario).where(Usuario.rol == Rol.administrador, Usuario.activo))


def _liberar_tickets(db: Session, usuario: Usuario, autor: Usuario) -> None:
    """Los tickets abiertos que el usuario ya no puede atender regresan a la bandeja de su área."""
    puede = usuario.activo and usuario.rol in (Rol.personal, Rol.administrador)
    areas = usuario.area_ids if usuario.rol == Rol.personal else None  # el administrador atiende todas

    abiertos = db.scalars(
        select(Ticket).where(Ticket.asignado_a == usuario.id, Ticket.estado.not_in(ESTADOS_FINALES))
    ).all()
    for ticket in abiertos:
        if puede and (areas is None or ticket.area_id in areas):
            continue
        ticket.asignado_a = None
        db.add(HistorialEstado(
            ticket_id=ticket.id,
            estado_anterior=ticket.estado,
            estado_nuevo=ticket.estado,
            usuario_id=autor.id,
            nota=f"Ticket liberado: {usuario.nombre} ya no atiende esta área",
        ))


def preregistrar(db: Session, correo: str, nombre: str, rol: Rol, claves_area: list[str]) -> Usuario:
    if rol == Rol.solicitante:
        raise ReglaNegocioError("Los solicitantes se registran solos al iniciar sesión; pre-registra solo personal o administradores")
    correo = _validar_correo(correo)
    if db.scalar(select(Usuario).where(Usuario.correo == correo)):
        raise ReglaNegocioError("Ya existe un usuario con ese correo; edítalo en lugar de registrarlo de nuevo")

    areas = _areas(db, claves_area) if rol == Rol.personal else []
    usuario = Usuario(correo=correo, nombre=nombre.strip(), rol=rol, activo=True, google_sub=None)
    _validar_rol(usuario, rol, areas)
    usuario.areas = areas
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


def editar(db: Session, usuario: Usuario, cambios: dict[str, Any], autor: Usuario) -> Usuario:
    rol = cambios.get("rol", usuario.rol)
    activo = cambios.get("activo", usuario.activo)

    if usuario.id == autor.id and (rol != Rol.administrador or not activo):
        raise ReglaNegocioError("No puedes quitarte el rol de Administrador ni desactivar tu propia cuenta")
    if usuario.rol == Rol.administrador and usuario.activo and (rol != Rol.administrador or not activo):
        if _administradores_activos(db) <= 1:
            raise ReglaNegocioError("Debe quedar al menos un administrador activo")

    if "areas" in cambios:
        areas = _areas(db, cambios["areas"])
    else:
        areas = list(usuario.areas)
    if rol != Rol.personal:
        areas = []  # solo el personal pertenece a áreas; el administrador ve todas
    _validar_rol(usuario, rol, areas)

    if "nombre" in cambios:
        usuario.nombre = cambios["nombre"].strip()
    usuario.rol = rol
    usuario.activo = activo
    usuario.areas = areas
    db.flush()
    _liberar_tickets(db, usuario, autor)
    db.commit()
    db.refresh(usuario)
    return usuario


def buscar(db: Session, texto: str | None, rol: Rol | None, area: str | None) -> list[Usuario]:
    q = select(Usuario).order_by(Usuario.nombre)
    if texto:
        patron = f"%{texto.strip().lower()}%"
        q = q.where(
            func.lower(Usuario.nombre).like(patron)
            | func.lower(Usuario.correo).like(patron)
            | func.lower(func.coalesce(Usuario.correo_institucional, "")).like(patron)
        )
    if rol:
        q = q.where(Usuario.rol == rol)
    if area:
        q = q.where(Usuario.areas.any(Area.clave == area))
    return list(db.scalars(q.limit(100)).all())

"""Inicio de sesión con Google Workspace (RF-01).

El frontend obtiene un ID token de Google (Google Identity Services) y lo envía
aquí. Se verifica la firma con las llaves públicas de Google y que el token sea
para nuestro Client ID. Se aceptan cuentas institucionales y personales: quien no
puede entrar a su correo del IPN necesita otra forma de pedir ayuda.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Conversacion, Rol, Ticket, Usuario
from app.services.tickets import ReglaNegocioError
from app.services.usuarios import DOMINIOS


class TokenInvalido(Exception):
    pass


def verificar_token(credencial: str) -> dict:
    """Devuelve los datos del token o lanza TokenInvalido. Las pruebas lo sustituyen."""
    from google.auth.transport import requests
    from google.oauth2 import id_token

    try:
        return id_token.verify_oauth2_token(credencial, requests.Request(), get_settings().google_client_id)
    except ValueError as e:
        raise TokenInvalido(str(e)) from e


def iniciar_sesion(db: Session, datos: dict) -> tuple[Usuario, Usuario | None]:
    """Inicia sesión con cualquier cuenta de Google verificada.

    Devuelve (usuario, cuenta_por_vincular). La segunda es una cuenta personal que
    declaró como suyo el correo institucional con el que se acaba de entrar; la
    unión solo ocurre si la persona lo confirma (POST /auth/vincular), para que
    nadie pueda apropiarse de la cuenta de otro declarando su correo.
    """
    correo = str(datos.get("email", "")).lower()
    if not datos.get("email_verified"):
        raise ReglaNegocioError("Google no ha verificado este correo")

    sub = str(datos["sub"])
    nombre = (datos.get("name") or correo.split("@")[0]).strip()
    por_vincular = None

    usuario = db.scalar(
        select(Usuario).where((Usuario.google_sub == sub) | (Usuario.google_sub_institucional == sub))
    )
    if usuario is None:
        usuario = db.scalar(select(Usuario).where(Usuario.correo == correo))
        if usuario is not None:
            if usuario.google_sub is not None:
                raise ReglaNegocioError("Este correo ya está vinculado a otra cuenta de Google")
            # Personal pre-registrado por el administrador
            usuario.google_sub = sub
            usuario.nombre = nombre
        else:
            # Primer ingreso: se registra como solicitante (cuenta institucional o personal)
            usuario = Usuario(google_sub=sub, correo=correo, nombre=nombre, rol=Rol.solicitante, activo=True)
            db.add(usuario)
            if correo.endswith(DOMINIOS):
                por_vincular = db.scalar(select(Usuario).where(
                    Usuario.correo_institucional == correo, Usuario.google_sub_institucional.is_(None)
                ))

    if not usuario.activo:
        raise ReglaNegocioError("Tu cuenta está desactivada; acude a la UDI")
    db.commit()
    db.refresh(usuario)
    return usuario, por_vincular


def cuenta_declarante(db: Session, usuario: Usuario) -> Usuario | None:
    """Cuenta personal que declaró el correo institucional con el que entra este usuario."""
    if not usuario.acceso_institucional:
        return None
    return db.scalar(select(Usuario).where(
        Usuario.correo_institucional == usuario.correo,
        Usuario.google_sub_institucional.is_(None),
        Usuario.id != usuario.id,
    ))


def vincular(db: Session, usuario: Usuario, unir: bool) -> Usuario:
    """Resuelve la vinculación pendiente. Devuelve el usuario con el que continúa la sesión."""
    declarante = cuenta_declarante(db, usuario)
    if declarante is None:
        raise ReglaNegocioError("No hay ninguna cuenta pendiente de vincular")
    if not unir:
        # No es suya: la otra cuenta pierde el correo que declaró y deberá registrar el correcto
        declarante.correo_institucional = None
        db.commit()
        return usuario

    tiene_actividad = db.scalar(select(Conversacion.id).where(Conversacion.usuario_id == usuario.id).limit(1)) or \
        db.scalar(select(Ticket.id).where(Ticket.solicitante_id == usuario.id).limit(1))
    if tiene_actividad or usuario.rol != Rol.solicitante:
        raise ReglaNegocioError("Esta cuenta ya tiene actividad; pide a la UDI que unifique las cuentas")

    # La cuenta personal conserva su historial y queda verificada con esta identidad institucional
    sub_institucional = usuario.google_sub
    db.delete(usuario)
    db.flush()
    declarante.google_sub_institucional = sub_institucional
    db.commit()
    db.refresh(declarante)
    return declarante


def enmascarar(correo: str) -> str:
    local, _, dominio = correo.partition("@")
    return f"{local[:1]}{'*' * max(3, len(local) - 1)}@{dominio}"

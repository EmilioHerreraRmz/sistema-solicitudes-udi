from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import DOMINIOS_IPN, Usuario
from app.schemas import DevLoginIn, GoogleLoginIn, PerfilIn, TokenOut, UsuarioOut, VincularIn
from app.security import crear_token, usuario_actual
from app.services import google_sso
from app.services.tickets import ReglaNegocioError

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/dev-login", response_model=TokenOut)
def dev_login(datos: DevLoginIn, db: Session = Depends(get_db)):
    """Inicio de sesión simulado para desarrollo: entra como un usuario existente por su correo.

    Se reemplazará por el SSO de Google Workspace (RF-01).
    """
    if not get_settings().dev_login:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    usuario = db.scalar(select(Usuario).where(Usuario.correo == datos.correo.lower(), Usuario.activo))
    if usuario is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No existe un usuario activo con ese correo")
    return _token(db, usuario)


def _token(db: Session, usuario: Usuario) -> TokenOut:
    declarante = google_sso.cuenta_declarante(db, usuario)
    return TokenOut(
        access_token=crear_token(usuario),
        usuario=UsuarioOut.model_validate(usuario),
        vincular_con=google_sso.enmascarar(declarante.correo) if declarante else None,
    )


@router.post("/google", response_model=TokenOut)
def login_google(datos: GoogleLoginIn, db: Session = Depends(get_db)):
    """Inicio de sesión con Google (RF-01): cuenta institucional o personal.

    Registra como solicitante a quien entra por primera vez y vincula al personal pre-registrado.
    Si otra cuenta declaró como suyo este correo institucional, `vincular_con` lo indica.
    """
    if not get_settings().google_client_id:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El inicio de sesión con Google no está configurado")
    try:
        claims = google_sso.verificar_token(datos.credencial)
    except google_sso.TokenInvalido:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "El token de Google no es válido o expiró")
    try:
        usuario, _ = google_sso.iniciar_sesion(db, claims)
    except ReglaNegocioError as e:
        db.rollback()
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    return _token(db, usuario)


@router.post("/vincular", response_model=TokenOut)
def vincular(datos: VincularIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """Confirma (o rechaza) que la cuenta personal que declaró este correo institucional es de la misma persona.

    Al unir, la sesión continúa con la cuenta personal, que conserva su historial y queda verificada.
    """
    try:
        resultado = google_sso.vincular(db, usuario, datos.unir)
    except ReglaNegocioError as e:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    return _token(db, resultado)


@router.get("/me", response_model=UsuarioOut)
def yo(usuario: Usuario = Depends(usuario_actual)):
    return usuario


@router.post("/me/aviso-privacidad", response_model=UsuarioOut)
def aceptar_aviso(usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """Registra que la persona leyó la versión vigente del aviso de privacidad (RNF-02)."""
    version = get_settings().aviso_privacidad_version
    if usuario.aviso_privacidad_version != version:
        usuario.aviso_privacidad_version = version
        usuario.aviso_privacidad_aceptado_en = datetime.now(timezone.utc)
        db.commit()
    return usuario


@router.put("/me/perfil", response_model=UsuarioOut)
def completar_perfil(datos: PerfilIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """Boleta o número de empleado y teléfono; se capturan una sola vez (RF-01).

    Quien entra con cuenta personal indica además su correo institucional, o que aún no tiene uno.
    """
    if not usuario.acceso_institucional:
        if datos.sin_correo_institucional:
            usuario.correo_institucional, usuario.sin_correo_institucional = None, True
        elif datos.correo_institucional:
            correo_ipn = datos.correo_institucional.lower()
            if not correo_ipn.endswith(DOMINIOS_IPN):
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "El correo institucional debe ser @alumno.ipn.mx o @ipn.mx")
            if correo_ipn != usuario.correo_institucional and db.scalar(
                select(Usuario.id).where((Usuario.correo == correo_ipn) | (Usuario.correo_institucional == correo_ipn))
            ):
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    "Ese correo institucional ya está registrado en otra cuenta. Si es tuyo, entra con él o acude a la UDI",
                )
            usuario.correo_institucional, usuario.sin_correo_institucional = correo_ipn, False
        else:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Indica tu correo institucional o marca que aún no tienes uno",
            )
    usuario.boleta_empleado = datos.boleta_empleado.upper()
    usuario.telefono = datos.telefono
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Esa boleta o número de empleado ya está registrado")
    db.refresh(usuario)
    return usuario

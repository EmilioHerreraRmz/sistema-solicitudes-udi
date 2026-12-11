from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import EstadoTicket, Rol


class _Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------
# Usuarios
# ---------------------------------------------------------------------

class AreaOut(_Orm):
    id: int
    clave: str
    nombre: str


class UsuarioOut(_Orm):
    id: int
    correo: str
    nombre: str
    boleta_empleado: str | None
    telefono: str | None
    rol: Rol
    perfil_completo: bool
    acceso_institucional: bool
    cuenta_verificada: bool
    correo_institucional: str | None
    sin_correo_institucional: bool
    aviso_pendiente: bool
    areas: list[AreaOut]


class UsuarioBreve(_Orm):
    id: int
    nombre: str
    cuenta_verificada: bool = True


class DevLoginIn(BaseModel):
    correo: EmailStr


class GoogleLoginIn(BaseModel):
    credencial: str = Field(description="ID token que entrega Google Identity Services al frontend")


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut
    # Cuenta personal (enmascarada) que declaró el correo con el que se entró; se confirma con /auth/vincular
    vincular_con: str | None = None


class VincularIn(BaseModel):
    unir: bool = Field(description="True si la cuenta personal es de la misma persona")


class PerfilIn(BaseModel):
    boleta_empleado: str = Field(min_length=4, max_length=20, pattern=r"^[A-Za-z0-9]+$")
    telefono: str = Field(pattern=r"^[0-9]{10}$")
    # Solo para quien entra con cuenta personal
    correo_institucional: EmailStr | None = None
    sin_correo_institucional: bool = False


# ---------------------------------------------------------------------
# Servicios (base de conocimiento)
# ---------------------------------------------------------------------

class CampoOut(_Orm):
    clave: str
    etiqueta: str
    tipo: str
    obligatorio: bool
    opciones: list[dict[str, Any]] | None
    pregunta: str


class RequisitoOut(_Orm):
    id: int
    nombre: str
    formatos: list[str]
    tamano_max_mb: int
    obligatorio: bool


class ServicioOut(_Orm):
    id: int
    clave: str
    nombre: str
    descripcion: str
    area: AreaOut | None
    campos: list[CampoOut]
    requisitos: list[RequisitoOut]


class ServicioBreve(_Orm):
    clave: str
    nombre: str


# ---------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------

class TicketIn(BaseModel):
    servicio: str = Field(description="Clave del servicio: correo, laptop o soporte")
    descripcion: str = Field(min_length=10, max_length=2000)
    datos: dict[str, Any] = {}


class HistorialOut(_Orm):
    estado_anterior: EstadoTicket | None
    estado_nuevo: EstadoTicket
    usuario: UsuarioBreve | None
    nota: str | None
    creado_en: datetime


class ComentarioOut(_Orm):
    id: int
    autor: UsuarioBreve
    texto: str
    creado_en: datetime


class TicketResumen(_Orm):
    folio: str
    servicio: ServicioBreve
    area: AreaOut
    estado: EstadoTicket
    descripcion: str
    solicitante: UsuarioBreve
    asignado: UsuarioBreve | None
    creado_en: datetime
    cerrado_en: datetime | None


class EvidenciaOut(_Orm):
    id: int
    nombre_archivo: str
    tipo_mime: str
    tamano_bytes: int
    requisito: RequisitoOut | None
    subido_en: datetime


class SolicitanteContacto(_Orm):
    """Datos de contacto obligatorios de toda solicitud (requerimientos, campos comunes)."""
    id: int
    nombre: str
    correo: str  # de acceso: recibe las notificaciones
    correo_ipn: str | None
    cuenta_verificada: bool
    boleta_empleado: str | None
    telefono: str | None


class TicketDetalle(TicketResumen):
    solicitante: SolicitanteContacto
    datos: dict[str, Any]
    historial: list[HistorialOut]
    comentarios: list[ComentarioOut]
    evidencias: list[EvidenciaOut]


class CambioEstadoIn(BaseModel):
    estado: EstadoTicket
    nota: str | None = Field(default=None, max_length=1000)


class ReasignarAreaIn(BaseModel):
    area: str = Field(description="Clave del área destino")
    nota: str | None = Field(default=None, max_length=1000)


class ComentarioIn(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


# ---------------------------------------------------------------------
# Conversaciones con el asistente
# ---------------------------------------------------------------------

class MensajeIn(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


class MensajeOut(_Orm):
    id: int
    emisor: str
    contenido: str
    creado_en: datetime


class ConversacionOut(BaseModel):
    id: int
    estado: str
    servicio: ServicioBreve | None
    esperando_confirmacion: bool
    ticket_folio: str | None
    mensajes: list[MensajeOut]
    evidencias: list[EvidenciaOut]
    iniciada_en: datetime

    @classmethod
    def desde(cls, conv) -> "ConversacionOut":
        return cls(
            id=conv.id,
            estado=conv.estado,
            servicio=ServicioBreve.model_validate(conv.servicio) if conv.servicio else None,
            esperando_confirmacion=bool((conv.borrador or {}).get("esperando_confirmacion")),
            ticket_folio=conv.ticket.folio if conv.ticket else None,
            mensajes=[MensajeOut.model_validate(m) for m in conv.mensajes],
            evidencias=[EvidenciaOut.model_validate(e) for e in conv.evidencias],
            iniciada_en=conv.iniciada_en,
        )


# ---------------------------------------------------------------------
# Administración de la base de conocimiento (RF-12)
# ---------------------------------------------------------------------

class Opcion(BaseModel):
    valor: str = Field(min_length=1, max_length=40)
    etiqueta: str = Field(min_length=1, max_length=100)
    area: str | None = Field(default=None, description="Clave del área a la que se envía el ticket con esta opción")


Autollenado = Literal["correo_contacto", "correo_institucional"]


class CampoAdminOut(_Orm):
    id: int
    clave: str
    etiqueta: str
    tipo: str
    obligatorio: bool
    opciones: list[dict[str, Any]] | None
    pregunta: str
    orden: int
    autollenado: str | None


class ServicioAdminOut(_Orm):
    id: int
    clave: str
    nombre: str
    descripcion: str
    activo: bool
    permite_cuenta_personal: bool
    area: AreaOut | None
    campos: list[CampoAdminOut]
    requisitos: list[RequisitoOut]


class ServicioCrear(BaseModel):
    clave: str = Field(description="Minúsculas, números o guion bajo; no se puede cambiar después")
    nombre: str = Field(min_length=3, max_length=100)
    descripcion: str = Field(min_length=10)
    area: str | None = Field(default=None, description="Clave del área; nulo si la define un campo de opción")
    permite_cuenta_personal: bool = False


class ServicioEditar(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=100)
    descripcion: str | None = Field(default=None, min_length=10)
    area: str | None = None
    activo: bool | None = None
    permite_cuenta_personal: bool | None = None


class CampoCrear(BaseModel):
    clave: str
    etiqueta: str = Field(min_length=2, max_length=100)
    tipo: str = Field(description="texto, numero, fecha, hora u opcion")
    obligatorio: bool = True
    opciones: list[Opcion] | None = None
    pregunta: str = Field(min_length=5, description="Pregunta que hace el asistente para obtener el dato")
    orden: int | None = Field(default=None, ge=1)
    autollenado: Autollenado | None = None


class CampoEditar(BaseModel):
    etiqueta: str | None = Field(default=None, min_length=2, max_length=100)
    obligatorio: bool | None = None
    opciones: list[Opcion] | None = None
    pregunta: str | None = Field(default=None, min_length=5)
    orden: int | None = Field(default=None, ge=1)
    autollenado: Autollenado | None = None


class RequisitoCrear(BaseModel):
    nombre: str = Field(min_length=3, max_length=100)
    formatos: list[str]
    tamano_max_mb: int = 5
    obligatorio: bool = True


class RequisitoEditar(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=100)
    formatos: list[str] | None = None
    tamano_max_mb: int | None = None
    obligatorio: bool | None = None


class ArticuloOut(_Orm):
    id: int
    servicio: ServicioBreve | None
    titulo: str
    contenido: str
    activo: bool
    actualizado_en: datetime


class ArticuloCrear(BaseModel):
    servicio: str | None = Field(default=None, description="Clave del servicio; nulo si es general")
    titulo: str = Field(min_length=3, max_length=150)
    contenido: str = Field(min_length=20)


class ArticuloEditar(BaseModel):
    servicio: str | None = None
    titulo: str | None = Field(default=None, min_length=3, max_length=150)
    contenido: str | None = Field(default=None, min_length=20)
    activo: bool | None = None


# ---------------------------------------------------------------------
# Gestión de usuarios (RF-02)
# ---------------------------------------------------------------------

class UsuarioAdminOut(_Orm):
    id: int
    correo: str
    nombre: str
    rol: Rol
    activo: bool
    areas: list[AreaOut]
    cuenta_verificada: bool
    correo_institucional: str | None
    registrado: bool = Field(description="False si fue pre-registrado y aún no inicia sesión")
    perfil_completo: bool
    creado_en: datetime


class UsuarioPreRegistro(BaseModel):
    correo: EmailStr
    nombre: str = Field(min_length=3, max_length=150)
    rol: Rol
    areas: list[str] = Field(default=[], description="Claves de área; obligatorias para el rol personal")


class UsuarioEditar(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=150)
    rol: Rol | None = None
    areas: list[str] | None = None
    activo: bool | None = None

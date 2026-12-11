"""Mapeo ORM de las tablas definidas en db/01_esquema.sql.

El esquema lo crean los scripts SQL; aquí solo se describe para consultarlo.
Si cambia una tabla, se actualizan ambos lados.
"""

import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Column, FetchedValue, ForeignKey, Integer, Table, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.config import get_settings


class Base(DeclarativeBase):
    pass


DOMINIOS_IPN = ("@ipn.mx", "@alumno.ipn.mx")


class Rol(str, enum.Enum):
    solicitante = "solicitante"
    personal = "personal"
    administrador = "administrador"


class EstadoTicket(str, enum.Enum):
    recibida = "recibida"
    en_revision = "en_revision"
    en_proceso = "en_proceso"
    concluida = "concluida"
    cancelada = "cancelada"


def _pg_enum(tipo: type[enum.Enum], nombre: str) -> ENUM:
    return ENUM(tipo, name=nombre, create_type=False, values_callable=lambda e: [m.value for m in e])


usuario_area = Table(
    "usuario_area",
    Base.metadata,
    Column("usuario_id", ForeignKey("usuario.id"), primary_key=True),
    Column("area_id", ForeignKey("area.id"), primary_key=True),
)


# ---------------------------------------------------------------------
# Usuarios y áreas
# ---------------------------------------------------------------------

class Area(Base):
    __tablename__ = "area"

    id: Mapped[int] = mapped_column(primary_key=True)
    clave: Mapped[str]
    nombre: Mapped[str]


class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[int] = mapped_column(primary_key=True)
    google_sub: Mapped[str | None]  # nulo: pre-registrado por el administrador
    correo: Mapped[str]
    nombre: Mapped[str]
    boleta_empleado: Mapped[str | None]
    telefono: Mapped[str | None]
    correo_institucional: Mapped[str | None]  # declarado por quien entra con cuenta personal
    sin_correo_institucional: Mapped[bool] = mapped_column(default=False)
    google_sub_institucional: Mapped[str | None]  # identidad institucional verificada al vincular
    rol: Mapped[Rol] = mapped_column(_pg_enum(Rol, "rol_usuario"))
    activo: Mapped[bool]
    creado_en: Mapped[datetime] = mapped_column(server_default=func.now())
    aviso_privacidad_version: Mapped[str | None]
    aviso_privacidad_aceptado_en: Mapped[datetime | None]

    areas: Mapped[list[Area]] = relationship(secondary=usuario_area, lazy="selectin")

    @property
    def aviso_pendiente(self) -> bool:
        """No ha leído la versión vigente del aviso de privacidad (RNF-02)."""
        return self.aviso_privacidad_version != get_settings().aviso_privacidad_version

    @property
    def acceso_institucional(self) -> bool:
        """Entra con una cuenta de Google del IPN."""
        return self.correo.endswith(DOMINIOS_IPN)

    @property
    def cuenta_verificada(self) -> bool:
        """Su pertenencia al IPN está comprobada por Google (acceso institucional o cuenta vinculada)."""
        return self.acceso_institucional or self.google_sub_institucional is not None

    @property
    def correo_ipn(self) -> str | None:
        return self.correo if self.acceso_institucional else self.correo_institucional

    @property
    def perfil_completo(self) -> bool:
        datos_ipn = self.acceso_institucional or bool(self.correo_institucional) or self.sin_correo_institucional
        return bool(self.boleta_empleado and self.telefono and datos_ipn)

    @property
    def registrado(self) -> bool:
        return self.google_sub is not None

    @property
    def area_ids(self) -> set[int]:
        return {a.id for a in self.areas}


# ---------------------------------------------------------------------
# Base de conocimiento
# ---------------------------------------------------------------------

class Servicio(Base):
    __tablename__ = "servicio"

    id: Mapped[int] = mapped_column(primary_key=True)
    clave: Mapped[str]
    nombre: Mapped[str]
    descripcion: Mapped[str] = mapped_column(Text)
    area_id: Mapped[int | None] = mapped_column(ForeignKey("area.id"))
    activo: Mapped[bool]
    permite_cuenta_personal: Mapped[bool] = mapped_column(default=False)

    area: Mapped[Area | None] = relationship(lazy="joined")
    campos: Mapped[list["CampoServicio"]] = relationship(
        order_by="CampoServicio.orden", lazy="selectin"
    )
    requisitos: Mapped[list["RequisitoEvidencia"]] = relationship(lazy="selectin")


class CampoServicio(Base):
    __tablename__ = "campo_servicio"

    id: Mapped[int] = mapped_column(primary_key=True)
    servicio_id: Mapped[int] = mapped_column(ForeignKey("servicio.id"))
    clave: Mapped[str]
    etiqueta: Mapped[str]
    tipo: Mapped[str]
    obligatorio: Mapped[bool]
    opciones: Mapped[list | None] = mapped_column(JSONB(none_as_null=True))  # None = NULL de SQL, no JSON null
    pregunta: Mapped[str] = mapped_column(Text)
    orden: Mapped[int]
    autollenado: Mapped[str | None]  # correo_contacto | correo_institucional


class RequisitoEvidencia(Base):
    __tablename__ = "requisito_evidencia"

    id: Mapped[int] = mapped_column(primary_key=True)
    servicio_id: Mapped[int] = mapped_column(ForeignKey("servicio.id"))
    nombre: Mapped[str]
    formatos: Mapped[list[str]] = mapped_column(ARRAY(Text))
    tamano_max_mb: Mapped[int]
    obligatorio: Mapped[bool]


class ArticuloConocimiento(Base):
    __tablename__ = "articulo_conocimiento"

    id: Mapped[int] = mapped_column(primary_key=True)
    servicio_id: Mapped[int | None] = mapped_column(ForeignKey("servicio.id"))
    titulo: Mapped[str]
    contenido: Mapped[str] = mapped_column(Text)
    activo: Mapped[bool]
    actualizado_en: Mapped[datetime] = mapped_column(server_default=func.now())

    servicio: Mapped[Servicio | None] = relationship(lazy="joined")


# ---------------------------------------------------------------------
# Conversación e IA
# ---------------------------------------------------------------------

class Conversacion(Base):
    __tablename__ = "conversacion"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    servicio_id: Mapped[int | None] = mapped_column(ForeignKey("servicio.id"))
    estado: Mapped[str] = mapped_column(server_default="activa")
    borrador: Mapped[dict] = mapped_column(JSONB, default=dict)
    iniciada_en: Mapped[datetime] = mapped_column(server_default=func.now())

    servicio: Mapped[Servicio | None] = relationship(lazy="joined")
    mensajes: Mapped[list["Mensaje"]] = relationship(order_by="Mensaje.id", lazy="selectin")
    evidencias: Mapped[list["Evidencia"]] = relationship(order_by="Evidencia.id", lazy="selectin")
    ticket: Mapped["Ticket | None"] = relationship(viewonly=True, lazy="selectin")


class Mensaje(Base):
    __tablename__ = "mensaje"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversacion_id: Mapped[int] = mapped_column(ForeignKey("conversacion.id"))
    emisor: Mapped[str]
    contenido: Mapped[str] = mapped_column(Text)
    intencion: Mapped[str | None]
    confianza: Mapped[Decimal | None]
    creado_en: Mapped[datetime] = mapped_column(server_default=func.now())


# ---------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------

class Ticket(Base):
    __tablename__ = "ticket"

    id: Mapped[int] = mapped_column(primary_key=True)
    # El folio lo genera la base de datos (TKT-AAAA-NNNN)
    folio: Mapped[str] = mapped_column(server_default=FetchedValue())
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    servicio_id: Mapped[int] = mapped_column(ForeignKey("servicio.id"))
    area_id: Mapped[int] = mapped_column(ForeignKey("area.id"))
    conversacion_id: Mapped[int | None] = mapped_column(ForeignKey("conversacion.id"))
    descripcion: Mapped[str] = mapped_column(Text)
    datos: Mapped[dict] = mapped_column(JSONB)
    estado: Mapped[EstadoTicket] = mapped_column(
        _pg_enum(EstadoTicket, "estado_ticket"), server_default="recibida"
    )
    asignado_a: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    creado_en: Mapped[datetime] = mapped_column(server_default=func.now())
    cerrado_en: Mapped[datetime | None]

    solicitante: Mapped[Usuario] = relationship(foreign_keys=[solicitante_id], lazy="joined")
    asignado: Mapped[Usuario | None] = relationship(foreign_keys=[asignado_a], lazy="joined")
    servicio: Mapped[Servicio] = relationship(lazy="joined")
    area: Mapped[Area] = relationship(lazy="joined")
    historial: Mapped[list["HistorialEstado"]] = relationship(
        order_by="HistorialEstado.id", lazy="selectin"
    )
    comentarios: Mapped[list["Comentario"]] = relationship(
        order_by="Comentario.id", lazy="selectin"
    )
    evidencias: Mapped[list["Evidencia"]] = relationship(
        order_by="Evidencia.id", lazy="selectin", viewonly=True
    )


class Evidencia(Base):
    __tablename__ = "evidencia"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversacion_id: Mapped[int] = mapped_column(ForeignKey("conversacion.id"))
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("ticket.id"))
    requisito_id: Mapped[int | None] = mapped_column(ForeignKey("requisito_evidencia.id"))
    nombre_archivo: Mapped[str]
    ruta: Mapped[str]
    tipo_mime: Mapped[str]
    tamano_bytes: Mapped[int] = mapped_column(Integer)
    subido_en: Mapped[datetime] = mapped_column(server_default=func.now())

    requisito: Mapped[RequisitoEvidencia | None] = relationship(lazy="joined")


class HistorialEstado(Base):
    __tablename__ = "historial_estado"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("ticket.id"))
    estado_anterior: Mapped[EstadoTicket | None] = mapped_column(_pg_enum(EstadoTicket, "estado_ticket"))
    estado_nuevo: Mapped[EstadoTicket] = mapped_column(_pg_enum(EstadoTicket, "estado_ticket"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    nota: Mapped[str | None] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(server_default=func.now())

    usuario: Mapped[Usuario | None] = relationship(lazy="joined")


class Comentario(Base):
    __tablename__ = "comentario"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("ticket.id"))
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    texto: Mapped[str] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(server_default=func.now())

    autor: Mapped[Usuario] = relationship(lazy="joined")

"""Administración de la base de conocimiento (RF-12, RNF-09).

Un servicio nuevo se configura solo con datos: el asistente lo reconoce porque
su catálogo se genera desde estas tablas. Las reglas de aquí evitan que una
edición deje al asistente sin poder completar o enrutar una solicitud.
"""

import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Area, ArticuloConocimiento, CampoServicio, RequisitoEvidencia, Servicio
from app.services.tickets import ReglaNegocioError

CLAVE = re.compile(r"^[a-z][a-z0-9_]{1,29}$")
TIPOS = {"texto", "numero", "fecha", "hora", "opcion"}
FORMATOS = {"pdf", "jpg", "png"}


def _clave_valida(clave: str, que: str) -> None:
    if not CLAVE.match(clave):
        raise ReglaNegocioError(f"La clave del {que} debe usar minúsculas, números o guion bajo y empezar con letra")


def area_por_clave(db: Session, clave: str | None) -> Area | None:
    if clave is None:
        return None
    area = db.scalar(select(Area).where(Area.clave == clave))
    if area is None:
        raise ReglaNegocioError(f"El área '{clave}' no existe")
    return area


def servicio_por_clave(db: Session, clave: str) -> Servicio:
    servicio = db.scalar(select(Servicio).where(Servicio.clave == clave))
    if servicio is None:
        raise ReglaNegocioError(f"El servicio '{clave}' no existe")
    return servicio


def _validar_opciones(db: Session, opciones: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not opciones:
        raise ReglaNegocioError("Un campo de opción necesita al menos una opción")
    limpias, vistos = [], set()
    for o in opciones:
        valor, etiqueta = str(o.get("valor", "")).strip(), str(o.get("etiqueta", "")).strip()
        if not valor or not etiqueta:
            raise ReglaNegocioError("Cada opción necesita valor y etiqueta")
        if valor in vistos:
            raise ReglaNegocioError(f"La opción '{valor}' está repetida")
        vistos.add(valor)
        limpia = {"valor": valor, "etiqueta": etiqueta}
        if o.get("area"):
            limpia["area"] = area_por_clave(db, o["area"]).clave
        limpias.append(limpia)
    return limpias


def verificar_enrutamiento(servicio: Servicio) -> None:
    """Un servicio activo sin área fija debe tener un campo de opción obligatorio
    cuyas opciones indiquen todas un área; si no, sus tickets no tendrían destino."""
    if servicio.area_id is not None or not servicio.activo:
        return
    for campo in servicio.campos:
        if campo.tipo == "opcion" and campo.obligatorio and all(o.get("area") for o in campo.opciones or []):
            return
    raise ReglaNegocioError(
        "Un servicio sin área fija necesita un campo de opción obligatorio en el que cada opción indique su área"
    )


# ---------------------------------------------------------------------
# Servicios
# ---------------------------------------------------------------------

def crear_servicio(
    db: Session, clave: str, nombre: str, descripcion: str, area: str | None, permite_cuenta_personal: bool = False
) -> Servicio:
    _clave_valida(clave, "servicio")
    if db.scalar(select(Servicio).where(Servicio.clave == clave)):
        raise ReglaNegocioError(f"Ya existe un servicio con la clave '{clave}'")
    area_obj = area_por_clave(db, area)
    # Nace inactivo si aún no tiene cómo enrutarse; se activa al completar sus campos
    servicio = Servicio(
        clave=clave, nombre=nombre.strip(), descripcion=descripcion.strip(),
        area_id=area_obj.id if area_obj else None, activo=area_obj is not None,
        permite_cuenta_personal=permite_cuenta_personal,
    )
    db.add(servicio)
    db.commit()
    db.refresh(servicio)
    return servicio


def editar_servicio(db: Session, servicio: Servicio, cambios: dict[str, Any]) -> Servicio:
    if "nombre" in cambios:
        servicio.nombre = cambios["nombre"].strip()
    if "descripcion" in cambios:
        servicio.descripcion = cambios["descripcion"].strip()
    if "area" in cambios:
        area = area_por_clave(db, cambios["area"])
        servicio.area_id = area.id if area else None
    if "activo" in cambios:
        servicio.activo = cambios["activo"]
    if cambios.get("permite_cuenta_personal") is not None:
        servicio.permite_cuenta_personal = cambios["permite_cuenta_personal"]
    db.flush()
    db.refresh(servicio)
    verificar_enrutamiento(servicio)
    db.commit()
    return servicio


# ---------------------------------------------------------------------
# Campos
# ---------------------------------------------------------------------

def crear_campo(db: Session, servicio: Servicio, datos: dict[str, Any]) -> CampoServicio:
    _clave_valida(datos["clave"], "campo")
    if datos["tipo"] not in TIPOS:
        raise ReglaNegocioError(f"Tipo no válido. Usa: {', '.join(sorted(TIPOS))}")
    if any(c.clave == datos["clave"] for c in servicio.campos):
        raise ReglaNegocioError(f"El servicio ya tiene un campo '{datos['clave']}'")
    opciones = _validar_opciones(db, datos.get("opciones")) if datos["tipo"] == "opcion" else None
    orden = datos.get("orden") or (max((c.orden for c in servicio.campos), default=0) + 1)
    campo = CampoServicio(
        servicio_id=servicio.id, clave=datos["clave"], etiqueta=datos["etiqueta"].strip(), tipo=datos["tipo"],
        obligatorio=datos.get("obligatorio", True), opciones=opciones, pregunta=datos["pregunta"].strip(), orden=orden,
        autollenado=datos.get("autollenado"),
    )
    db.add(campo)
    db.commit()
    db.refresh(campo)
    return campo


def editar_campo(db: Session, campo: CampoServicio, cambios: dict[str, Any]) -> CampoServicio:
    for atributo in ("etiqueta", "pregunta"):
        if atributo in cambios:
            setattr(campo, atributo, cambios[atributo].strip())
    if "obligatorio" in cambios:
        campo.obligatorio = cambios["obligatorio"]
    if "orden" in cambios:
        campo.orden = cambios["orden"]
    if "autollenado" in cambios:
        campo.autollenado = cambios["autollenado"]
    if "opciones" in cambios:
        if campo.tipo != "opcion":
            raise ReglaNegocioError("Solo los campos de tipo opción tienen opciones")
        campo.opciones = _validar_opciones(db, cambios["opciones"])
    _validar_y_guardar(db, campo.servicio_id)
    db.refresh(campo)
    return campo


def eliminar_campo(db: Session, campo: CampoServicio) -> None:
    """Los tickets anteriores conservan el dato; las solicitudes nuevas ya no lo piden."""
    servicio_id = campo.servicio_id
    db.delete(campo)
    _validar_y_guardar(db, servicio_id)


def _validar_y_guardar(db: Session, servicio_id: int) -> None:
    db.flush()
    servicio = db.get(Servicio, servicio_id)
    db.refresh(servicio)
    try:
        verificar_enrutamiento(servicio)
    except ReglaNegocioError:
        db.rollback()
        raise
    db.commit()


# ---------------------------------------------------------------------
# Requisitos de evidencia
# ---------------------------------------------------------------------

def _validar_requisito(datos: dict[str, Any]) -> None:
    if "formatos" in datos:
        formatos = datos["formatos"]
        if not formatos or not set(formatos) <= FORMATOS:
            raise ReglaNegocioError("Formatos permitidos: pdf, jpg o png")
    if "tamano_max_mb" in datos and not 1 <= datos["tamano_max_mb"] <= 10:
        raise ReglaNegocioError("El tamaño máximo debe estar entre 1 y 10 MB")


def crear_requisito(db: Session, servicio: Servicio, datos: dict[str, Any]) -> RequisitoEvidencia:
    _validar_requisito(datos)
    requisito = RequisitoEvidencia(
        servicio_id=servicio.id, nombre=datos["nombre"].strip(), formatos=sorted(set(datos["formatos"])),
        tamano_max_mb=datos.get("tamano_max_mb", 5), obligatorio=datos.get("obligatorio", True),
    )
    db.add(requisito)
    db.commit()
    db.refresh(requisito)
    return requisito


def editar_requisito(db: Session, requisito: RequisitoEvidencia, cambios: dict[str, Any]) -> RequisitoEvidencia:
    _validar_requisito(cambios)
    if "nombre" in cambios:
        requisito.nombre = cambios["nombre"].strip()
    if "formatos" in cambios:
        requisito.formatos = sorted(set(cambios["formatos"]))
    for atributo in ("tamano_max_mb", "obligatorio"):
        if atributo in cambios:
            setattr(requisito, atributo, cambios[atributo])
    db.commit()
    db.refresh(requisito)
    return requisito


# ---------------------------------------------------------------------
# Artículos
# ---------------------------------------------------------------------

def guardar_articulo(db: Session, articulo: ArticuloConocimiento | None, datos: dict[str, Any]) -> ArticuloConocimiento:
    if articulo is None:
        articulo = ArticuloConocimiento(activo=True)
        db.add(articulo)
    if "servicio" in datos:
        articulo.servicio_id = servicio_por_clave(db, datos["servicio"]).id if datos["servicio"] else None
    for atributo in ("titulo", "contenido"):
        if atributo in datos:
            setattr(articulo, atributo, datos[atributo].strip())
    if "activo" in datos:
        articulo.activo = datos["activo"]
    articulo.actualizado_en = func.now()
    db.commit()
    db.refresh(articulo)
    return articulo

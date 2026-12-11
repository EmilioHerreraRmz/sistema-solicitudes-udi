"""Administración de la base de conocimiento (RF-12). Solo rol Administrador."""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Area, ArticuloConocimiento, CampoServicio, RequisitoEvidencia, Rol, Servicio, Usuario
from app.schemas import (
    ArticuloCrear,
    ArticuloEditar,
    ArticuloOut,
    AreaOut,
    CampoAdminOut,
    CampoCrear,
    CampoEditar,
    RequisitoCrear,
    RequisitoEditar,
    RequisitoOut,
    ServicioAdminOut,
    ServicioCrear,
    ServicioEditar,
    UsuarioAdminOut,
    UsuarioEditar,
    UsuarioPreRegistro,
)
from app.security import requiere_rol, usuario_actual
from app.services import conocimiento as kb
from app.services import usuarios as usr
from app.services.tickets import ReglaNegocioError

router = APIRouter(prefix="/admin", tags=["Administración"], dependencies=[Depends(requiere_rol(Rol.administrador))])


def _ejecutar(db: Session, operacion: Callable[[], Any]) -> Any:
    """Convierte errores de reglas o de duplicados en respuestas claras y deshace cambios a medias."""
    try:
        return operacion()
    except ReglaNegocioError as e:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "El registro entra en conflicto con uno existente")


def _o_404(objeto, que: str):
    if objeto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{que} no encontrado")
    return objeto


def _servicio(db: Session, clave: str) -> Servicio:
    return _o_404(db.scalar(select(Servicio).where(Servicio.clave == clave)), "Servicio")


def _cambios(modelo) -> dict[str, Any]:
    return modelo.model_dump(exclude_unset=True)


@router.get("/areas", response_model=list[AreaOut])
def areas(db: Session = Depends(get_db)):
    return db.scalars(select(Area).order_by(Area.id)).all()


# ---------------------------------------------------------------------
# Servicios
# ---------------------------------------------------------------------

@router.get("/servicios", response_model=list[ServicioAdminOut])
def listar_servicios(db: Session = Depends(get_db)):
    """Todos los servicios, incluidos los inactivos."""
    return db.scalars(select(Servicio).order_by(Servicio.id)).all()


@router.post("/servicios", response_model=ServicioAdminOut, status_code=status.HTTP_201_CREATED)
def crear_servicio(datos: ServicioCrear, db: Session = Depends(get_db)):
    """Un servicio sin área fija nace inactivo hasta que tenga un campo de opción que defina el área."""
    return _ejecutar(db, lambda: kb.crear_servicio(db, datos.clave, datos.nombre, datos.descripcion, datos.area, datos.permite_cuenta_personal))


@router.patch("/servicios/{clave}", response_model=ServicioAdminOut)
def editar_servicio(clave: str, datos: ServicioEditar, db: Session = Depends(get_db)):
    servicio = _servicio(db, clave)
    return _ejecutar(db, lambda: kb.editar_servicio(db, servicio, _cambios(datos)))


# ---------------------------------------------------------------------
# Campos que pide el asistente
# ---------------------------------------------------------------------

@router.post("/servicios/{clave}/campos", response_model=CampoAdminOut, status_code=status.HTTP_201_CREATED)
def crear_campo(clave: str, datos: CampoCrear, db: Session = Depends(get_db)):
    servicio = _servicio(db, clave)
    return _ejecutar(db, lambda: kb.crear_campo(db, servicio, datos.model_dump()))


@router.patch("/campos/{campo_id}", response_model=CampoAdminOut)
def editar_campo(campo_id: int, datos: CampoEditar, db: Session = Depends(get_db)):
    campo = _o_404(db.get(CampoServicio, campo_id), "Campo")
    return _ejecutar(db, lambda: kb.editar_campo(db, campo, _cambios(datos)))


@router.delete("/campos/{campo_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_campo(campo_id: int, db: Session = Depends(get_db)):
    campo = _o_404(db.get(CampoServicio, campo_id), "Campo")
    _ejecutar(db, lambda: kb.eliminar_campo(db, campo))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------
# Documentos requeridos
# ---------------------------------------------------------------------

@router.post("/servicios/{clave}/requisitos", response_model=RequisitoOut, status_code=status.HTTP_201_CREATED)
def crear_requisito(clave: str, datos: RequisitoCrear, db: Session = Depends(get_db)):
    servicio = _servicio(db, clave)
    return _ejecutar(db, lambda: kb.crear_requisito(db, servicio, datos.model_dump()))


@router.patch("/requisitos/{requisito_id}", response_model=RequisitoOut)
def editar_requisito(requisito_id: int, datos: RequisitoEditar, db: Session = Depends(get_db)):
    requisito = _o_404(db.get(RequisitoEvidencia, requisito_id), "Requisito")
    return _ejecutar(db, lambda: kb.editar_requisito(db, requisito, _cambios(datos)))


@router.delete("/requisitos/{requisito_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_requisito(requisito_id: int, db: Session = Depends(get_db)):
    """Los archivos ya subidos se conservan; solo dejan de estar ligados al requisito."""
    requisito = _o_404(db.get(RequisitoEvidencia, requisito_id), "Requisito")
    db.delete(requisito)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------
# Artículos para orientar al usuario
# ---------------------------------------------------------------------

@router.get("/articulos", response_model=list[ArticuloOut])
def listar_articulos(db: Session = Depends(get_db)):
    return db.scalars(select(ArticuloConocimiento).order_by(ArticuloConocimiento.id)).all()


@router.post("/articulos", response_model=ArticuloOut, status_code=status.HTTP_201_CREATED)
def crear_articulo(datos: ArticuloCrear, db: Session = Depends(get_db)):
    return _ejecutar(db, lambda: kb.guardar_articulo(db, None, datos.model_dump()))


@router.patch("/articulos/{articulo_id}", response_model=ArticuloOut)
def editar_articulo(articulo_id: int, datos: ArticuloEditar, db: Session = Depends(get_db)):
    articulo = _o_404(db.get(ArticuloConocimiento, articulo_id), "Artículo")
    return _ejecutar(db, lambda: kb.guardar_articulo(db, articulo, _cambios(datos)))


@router.delete("/articulos/{articulo_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_articulo(articulo_id: int, db: Session = Depends(get_db)):
    articulo = _o_404(db.get(ArticuloConocimiento, articulo_id), "Artículo")
    db.delete(articulo)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------
# Usuarios, roles y áreas (RF-02)
# ---------------------------------------------------------------------

@router.get("/usuarios", response_model=list[UsuarioAdminOut])
def listar_usuarios(
    q: str | None = None, rol: Rol | None = None, area: str | None = None, db: Session = Depends(get_db)
):
    """Busca por nombre o correo; filtra por rol o área. Máximo 100 resultados."""
    return usr.buscar(db, q, rol, area)


@router.post("/usuarios", response_model=UsuarioAdminOut, status_code=status.HTTP_201_CREATED)
def preregistrar_usuario(datos: UsuarioPreRegistro, db: Session = Depends(get_db)):
    """Registra al personal o a un administrador antes de su primer inicio de sesión."""
    return _ejecutar(db, lambda: usr.preregistrar(db, datos.correo, datos.nombre, datos.rol, datos.areas))


@router.patch("/usuarios/{usuario_id}", response_model=UsuarioAdminOut)
def editar_usuario(
    usuario_id: int, datos: UsuarioEditar, db: Session = Depends(get_db), autor: Usuario = Depends(usuario_actual)
):
    """Cambia rol, áreas o estado. Los tickets que la persona ya no puede atender vuelven a la bandeja."""
    usuario = _o_404(db.get(Usuario, usuario_id), "Usuario")
    return _ejecutar(db, lambda: usr.editar(db, usuario, _cambios(datos), autor))

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Area, Servicio, Usuario
from app.schemas import AreaOut, ServicioOut
from app.security import usuario_actual

router = APIRouter(tags=["Servicios"])


@router.get("/servicios", response_model=list[ServicioOut])
def listar_servicios(db: Session = Depends(get_db), _: Usuario = Depends(usuario_actual)):
    """Servicios activos con los datos y evidencias que pide cada uno."""
    return db.scalars(select(Servicio).where(Servicio.activo).order_by(Servicio.id)).all()


@router.get("/areas", response_model=list[AreaOut])
def listar_areas(db: Session = Depends(get_db), _: Usuario = Depends(usuario_actual)):
    """Áreas de la UDI, p. ej. para reasignar un ticket."""
    return db.scalars(select(Area).order_by(Area.id)).all()

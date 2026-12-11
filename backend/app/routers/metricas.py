from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Rol, Usuario
from app.security import requiere_rol
from app.services import metricas

router = APIRouter(prefix="/metricas", tags=["Métricas"])


@router.get("")
def panel(
    desde: date | None = None,
    hasta: date | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(requiere_rol(Rol.personal, Rol.administrador)),
):
    """Indicadores del panel (RF-14). Por omisión, los últimos 30 días.

    El personal ve solo sus áreas; el administrador ve todas y además los indicadores del asistente.
    """
    hasta = hasta or date.today()
    desde = desde or hasta - timedelta(days=29)
    if desde > hasta:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "La fecha inicial es posterior a la final")
    if (hasta - desde).days > 366:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "El periodo máximo es de un año")
    areas = None if usuario.rol == Rol.administrador else usuario.area_ids
    return metricas.calcular(db, areas, desde, hasta)

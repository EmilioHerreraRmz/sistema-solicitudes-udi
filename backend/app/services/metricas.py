"""Indicadores del panel de operaciones (RF-14).

Las fechas se agrupan con la zona horaria de la Ciudad de México para que
"hoy" y los días de la gráfica coincidan con el horario de la UDI.
"""

from datetime import date, timedelta

from sqlalchemy import Date, case, cast, func, literal_column, select
from sqlalchemy.orm import Session

from app.models import Area, Conversacion, EstadoTicket, Mensaje, Servicio, Ticket

# Literales en el SQL (no parámetros) para que PostgreSQL reconozca la misma
# expresión en SELECT y GROUP BY.
ZONA = literal_column("'America/Mexico_City'")
SEMANA = literal_column("'week'")


def _dia(columna):
    return cast(func.timezone(ZONA, columna), Date)


def calcular(db: Session, area_ids: set[int] | None, desde: date, hasta: date) -> dict:
    """area_ids=None: todas las áreas (administrador)."""
    hoy = db.scalar(select(_dia(func.now())))

    def filtro(q):
        q = q.where(_dia(Ticket.creado_en).between(desde, hasta))
        return q if area_ids is None else q.where(Ticket.area_id.in_(area_ids))

    por_estado = dict(db.execute(filtro(select(Ticket.estado, func.count()).group_by(Ticket.estado))).all())
    total = sum(por_estado.values())

    def distribucion(modelo, columna_fk):
        filas = db.execute(filtro(
            select(modelo.nombre, func.count()).select_from(Ticket).join(modelo, modelo.id == columna_fk).group_by(modelo.nombre)
        )).all()
        return [{"nombre": n, "tickets": c, "porcentaje": round(100 * c / total, 1) if total else 0.0}
                for n, c in sorted(filas, key=lambda f: -f[1])]

    # Tiempo de resolución: de creado a concluido, en horas
    horas = func.extract("epoch", Ticket.cerrado_en - Ticket.creado_en) / 3600
    concluidos = filtro(select(horas).where(Ticket.estado == EstadoTicket.concluida)).subquery()
    promedio, mediana = db.execute(
        select(func.avg(concluidos.c[0]), func.percentile_cont(0.5).within_group(concluidos.c[0]))
    ).one()

    # Serie diaria: recibidos ese día y concluidos ese día
    recibidos = dict(db.execute(filtro(
        select(_dia(Ticket.creado_en), func.count()).group_by(_dia(Ticket.creado_en))
    )).all())
    q_concl = select(_dia(Ticket.cerrado_en), func.count()).where(
        Ticket.estado == EstadoTicket.concluida, _dia(Ticket.cerrado_en).between(desde, hasta)
    ).group_by(_dia(Ticket.cerrado_en))
    if area_ids is not None:
        q_concl = q_concl.where(Ticket.area_id.in_(area_ids))
    resueltos = dict(db.execute(q_concl).all())
    serie = []
    dia = desde
    while dia <= hasta:
        serie.append({"fecha": dia, "recibidos": recibidos.get(dia, 0), "concluidos": resueltos.get(dia, 0)})
        dia += timedelta(days=1)

    # Tiempo promedio por semana (lunes de cada semana)
    semana = func.date_trunc(SEMANA, func.timezone(ZONA, Ticket.creado_en))
    semanal = db.execute(filtro(
        select(cast(semana, Date), func.avg(horas), func.count())
        .where(Ticket.estado == EstadoTicket.concluida).group_by(semana).order_by(semana)
    )).all()

    return {
        "desde": desde,
        "hasta": hasta,
        "total": total,
        "por_estado": {e.value: por_estado.get(e, 0) for e in EstadoTicket},
        "abiertos": sum(por_estado.get(e, 0) for e in (EstadoTicket.recibida, EstadoTicket.en_revision, EstadoTicket.en_proceso)),
        "concluidos_hoy": resueltos.get(hoy, 0),
        "por_servicio": distribucion(Servicio, Ticket.servicio_id),
        "por_area": distribucion(Area, Ticket.area_id),
        "horas_resolucion": {
            "promedio": round(float(promedio), 1) if promedio is not None else None,
            "mediana": round(float(mediana), 1) if mediana is not None else None,
        },
        "serie_diaria": serie,
        "horas_por_semana": [{"semana": s, "promedio": round(float(p), 1), "tickets": n} for s, p, n in semanal],
        "asistente": _asistente(db, desde, hasta) if area_ids is None else None,
    }


def _asistente(db: Session, desde: date, hasta: date) -> dict:
    """Indicadores del módulo de IA: solo para el administrador."""
    en_rango = _dia(Conversacion.iniciada_en).between(desde, hasta)
    estados = dict(db.execute(select(Conversacion.estado, func.count()).where(en_rango).group_by(Conversacion.estado)).all())
    total = sum(estados.values())

    mensajes = db.execute(
        select(
            func.count(),
            func.count(case((Mensaje.intencion == "fuera_alcance", 1))),
            func.avg(Mensaje.confianza),
        )
        .join(Conversacion, Conversacion.id == Mensaje.conversacion_id)
        .where(en_rango, Mensaje.emisor == "usuario")
    ).one()

    return {
        "conversaciones": total,
        "con_ticket": estados.get("ticket_generado", 0),
        "abandonadas": estados.get("abandonada", 0),
        "en_curso": estados.get("activa", 0),
        "tasa_conversion": round(100 * estados.get("ticket_generado", 0) / total, 1) if total else 0.0,
        "mensajes_usuario": mensajes[0],
        "mensajes_fuera_alcance": mensajes[1],
        "confianza_promedio": round(float(mensajes[2]), 3) if mensajes[2] is not None else None,
    }

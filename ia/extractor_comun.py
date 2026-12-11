"""Definiciones compartidas del extractor de datos (reconocimiento de entidades).

El extractor marca en el mensaje los fragmentos que corresponden a los datos que
pide cada servicio. Cada tipo de entidad se asocia a un campo de la base de
conocimiento: los de texto se copian tal cual, las fechas y horas se convierten
con reglas (backend/app/ia/normalizar.py) y las de opción fijan un valor.
"""

import json
import sys
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).parent
DATOS = RAIZ / "datos"
RESULTADOS = RAIZ / "resultados"
sys.path.insert(0, str(RAIZ.parent / "backend"))

from app.ia import normalizar  # noqa: E402

# Tipo de entidad → campo de la base de conocimiento (y valor fijo para los campos de opción)
ENTIDADES = {
    "FECHA": {"campo": "fecha", "tipo": "fecha"},
    "HORA_INICIO": {"campo": "hora_inicio", "tipo": "hora"},
    "HORA_FIN": {"campo": "hora_fin", "tipo": "hora"},
    "ASIGNATURA": {"campo": "asignatura", "tipo": "texto"},
    "DOCENTE": {"campo": "docente", "tipo": "texto"},
    "UBICACION": {"campo": "ubicacion", "tipo": "texto"},
    "EQUIPO": {"campo": "equipo", "tipo": "texto"},
    "TRAMITE_BLOQUEO": {"campo": "tipo_tramite", "tipo": "opcion", "valor": "bloqueo"},
    "TRAMITE_CONTRASENA": {"campo": "tipo_tramite", "tipo": "opcion", "valor": "contrasena"},
    "TRAMITE_NUEVA": {"campo": "tipo_tramite", "tipo": "opcion", "valor": "cuenta_nueva"},
    "FALLA_RED": {"campo": "tipo_falla", "tipo": "opcion", "valor": "red"},
    "FALLA_EQUIPO": {"campo": "tipo_falla", "tipo": "opcion", "valor": "equipo"},
}
TIPOS = list(ENTIDADES)
# Esquema BIO: B- inicia una entidad, I- la continúa, O fuera de toda entidad
ETIQUETAS_BIO = ["O"] + [f"{p}-{t}" for t in TIPOS for p in ("B", "I")]


def cargar(nombre: str) -> list[dict]:
    """Cada línea: {"texto", "entidades": [{"inicio", "fin", "tipo"}], "origen"}."""
    with (DATOS / nombre).open(encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


def guardar(nombre: str, ejemplos: list[dict]) -> None:
    DATOS.mkdir(exist_ok=True)
    with (DATOS / nombre).open("w", encoding="utf-8") as f:
        for e in ejemplos:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def guardar_json(nombre: str, datos: dict) -> None:
    RESULTADOS.mkdir(exist_ok=True)
    (RESULTADOS / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def alinear(texto: str, fragmentos: list[tuple[str, str]]) -> list[dict] | None:
    """Ubica cada fragmento anotado en el texto, en orden y sin traslapes.

    Devuelve las entidades con posiciones de carácter, o None si algún fragmento
    no aparece literalmente (el ejemplo se descarta en lugar de adivinar).
    """
    entidades, desde, bajo = [], 0, texto.lower()
    for frag, tipo in fragmentos:
        frag = frag.strip(" .,;:¿?¡!\"'")
        if not frag or tipo not in ENTIDADES:
            return None
        i = texto.find(frag, desde)
        if i < 0:
            i = bajo.find(frag.lower(), desde)
        if i < 0:
            # El modelo a veces anota en otro orden: se busca desde el inicio sin traslapar
            i = bajo.find(frag.lower())
            if i < 0 or any(i < e["fin"] and i + len(frag) > e["inicio"] for e in entidades):
                return None
        entidades.append({"inicio": i, "fin": i + len(frag), "tipo": tipo})
        desde = i + len(frag)
    return sorted(entidades, key=lambda e: e["inicio"])


# ---------------------------------------------------------------------
# De entidades a datos del servicio (lo que usa el asistente)
# ---------------------------------------------------------------------

def a_datos(texto: str, entidades: list[dict], hoy: date) -> dict[str, str]:
    """Convierte entidades en {campo: valor}; una fecha u hora que no se entiende se omite."""
    datos: dict[str, str] = {}
    for e in entidades:
        meta = ENTIDADES[e["tipo"]]
        fragmento = texto[e["inicio"]:e["fin"]]
        if meta["tipo"] == "fecha":
            valor = normalizar.fecha(fragmento, hoy)
        elif meta["tipo"] == "hora":
            valor = normalizar.hora(fragmento)
        elif meta["tipo"] == "opcion":
            valor = meta["valor"]
        else:
            valor = fragmento.strip()
        if valor and meta["campo"] not in datos:
            datos[meta["campo"]] = valor
    return datos


CAMPOS_SERVICIO = {
    "laptop": {"fecha", "hora_inicio", "hora_fin", "asignatura", "docente"},
    "soporte": {"tipo_falla", "ubicacion", "equipo"},
    "correo": {"tipo_tramite"},
}


def servicio_de(entidades: list[dict]) -> str | None:
    """Servicio al que pertenece el mensaje según sus datos anotados.

    El trámite o la falla lo definen; si no, los datos propios del préstamo
    (un préstamo puede mencionar el salón, que no es un campo del préstamo).
    """
    tipos = {e["tipo"] for e in entidades}
    if tipos & {"TRAMITE_BLOQUEO", "TRAMITE_CONTRASENA", "TRAMITE_NUEVA"}:
        return "correo"
    if tipos & {"FALLA_RED", "FALLA_EQUIPO"}:
        return "soporte"
    if tipos & {"FECHA", "HORA_INICIO", "HORA_FIN", "ASIGNATURA", "DOCENTE"}:
        return "laptop"
    if tipos & {"UBICACION", "EQUIPO"}:
        return "soporte"
    return None


def comparable(valor: str) -> str:
    sin_acentos = "".join(c for c in unicodedata.normalize("NFD", valor.lower()) if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in sin_acentos).split())


def mismo_valor(campo: str, real: str, predicho: str) -> bool:
    """Fechas, horas y opciones: iguales. Texto: igual o contenido uno en otro tras normalizar
    ("Martínez" y "profe Martínez" cuentan como el mismo docente)."""
    tipo = next(m["tipo"] for m in ENTIDADES.values() if m["campo"] == campo)
    if tipo != "texto":
        return real == predicho
    a, b = comparable(real), comparable(predicho)
    return bool(a) and bool(b) and (a == b or f" {a} " in f" {b} " or f" {b} " in f" {a} ")


def metricas_datos(reales: list[dict[str, str]], predichos: list[dict[str, str]]) -> dict:
    """Precisión, exhaustividad y F1 sobre los pares (campo, valor), en total y por campo."""
    campos = sorted({m["campo"] for m in ENTIDADES.values()})
    cuenta = {c: {"vp": 0, "fp": 0, "fn": 0} for c in campos}
    exactos = 0
    for real, pred in zip(reales, predichos):
        todo_bien = True
        for c in campos:
            r, p = real.get(c), pred.get(c)
            if r and p and mismo_valor(c, r, p):
                cuenta[c]["vp"] += 1
            else:
                if p:
                    cuenta[c]["fp"] += 1
                if r:
                    cuenta[c]["fn"] += 1
                if r or p:
                    todo_bien = False
        exactos += todo_bien

    def prf(vp, fp, fn):
        p = vp / (vp + fp) if vp + fp else 0.0
        r = vp / (vp + fn) if vp + fn else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        return {"precision": round(p, 4), "exhaustividad": round(r, 4), "f1": round(f, 4), "soporte": vp + fn}

    total = {k: sum(v[k] for v in cuenta.values()) for k in ("vp", "fp", "fn")}
    return {
        "micro": prf(**total),
        "mensajes_exactos": round(exactos / len(reales), 4) if reales else 0.0,
        "por_campo": {c: prf(**v) for c, v in cuenta.items() if sum(v.values())},
    }

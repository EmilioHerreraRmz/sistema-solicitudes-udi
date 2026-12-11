"""Convierte fechas y horas escritas en lenguaje cotidiano a los formatos del sistema.

El extractor propio (BETO) solo marca en qué parte del mensaje está cada dato
("el martes", "de 3 a 5"); estas reglas lo convierten al formato que valida el
servidor (AAAA-MM-DD y HH:MM). Son deterministas, sin modelo, para que el
resultado se pueda auditar.

No depende del resto de la aplicación: los programas de entrenamiento en ../ia
también lo usan para evaluar.
"""

import re
import unicodedata
from datetime import date, timedelta

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
MESES = {
    "enero": 1, "ene": 1, "febrero": 2, "feb": 2, "marzo": 3, "mar": 3, "abril": 4, "abr": 4,
    "mayo": 5, "may": 5, "junio": 6, "jun": 6, "julio": 7, "jul": 7, "agosto": 8, "ago": 8,
    "septiembre": 9, "setiembre": 9, "sep": 9, "sept": 9, "octubre": 10, "oct": 10,
    "noviembre": 11, "nov": 11, "diciembre": 12, "dic": 12,
}
NUMEROS = {
    "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
    "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
}


def simplificar(texto: str) -> str:
    """Minúsculas, sin acentos y con espacios simples."""
    sin_acentos = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    return " ".join(sin_acentos.split())


def _numero(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return NUMEROS.get(token)


# ---------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------

_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DIA_MES = re.compile(r"\b(\d{1,2}|[a-z]+)\s*(?:de\s+)?(" + "|".join(sorted(MESES, key=len, reverse=True)) + r")\.?\b(?:\s*(?:de|del)?\s*(\d{4}))?")
_BARRAS = re.compile(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b")
_SOLO_DIA = re.compile(r"\b(?:el|dia|para el)\s+(\d{1,2})\b|^(\d{1,2})$")


def _construir(anio: int, mes: int, dia: int) -> date | None:
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None


def _sin_anio(hoy: date, mes: int, dia: int) -> date | None:
    """Sin año explícito se entiende la próxima vez que ocurre (un trámite no se pide para el pasado)."""
    d = _construir(hoy.year, mes, dia)
    if d is not None and d < hoy - timedelta(days=7):
        d = _construir(hoy.year + 1, mes, dia)
    return d


def fecha(texto: str, hoy: date) -> str | None:
    """'mañana', 'el martes', '4 de noviembre', '04/11' → AAAA-MM-DD, o None si no se reconoce."""
    t = simplificar(texto)
    if m := _ISO.search(t):
        d = _construir(int(m[1]), int(m[2]), int(m[3]))
        return d.isoformat() if d else None
    if "pasado manana" in t:
        return (hoy + timedelta(days=2)).isoformat()
    if re.search(r"\bmanana\b", t) and not re.search(r"\bde la manana\b", t):
        return (hoy + timedelta(days=1)).isoformat()
    if re.search(r"\bhoy\b", t):
        return hoy.isoformat()

    if m := _DIA_MES.search(t):
        dia = _numero(m[1])
        if dia is not None:
            d = _construir(int(m[3]), MESES[m[2]], dia) if m[3] else _sin_anio(hoy, MESES[m[2]], dia)
            return d.isoformat() if d else None
    if m := _BARRAS.search(t):
        dia, mes = int(m[1]), int(m[2])
        if m[3]:
            anio = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
            d = _construir(anio, mes, dia)
        else:
            d = _sin_anio(hoy, mes, dia)
        return d.isoformat() if d else None

    for i, nombre in enumerate(DIAS):
        if re.search(rf"\b{nombre}\b", t):
            delta = (i - hoy.weekday()) % 7
            # "el martes" dicho en martes es el de la próxima semana; "hoy martes" ya se resolvió arriba
            if delta == 0:
                delta = 7
            if re.search(r"\b(proximo|siguiente|que viene)\b", t) and delta < 7 and "semana" in t:
                delta += 7
            return (hoy + timedelta(days=delta)).isoformat()

    if m := _SOLO_DIA.search(t):
        dia = int(m[1] or m[2])
        d = _construir(hoy.year, hoy.month, dia)
        if d is not None and d < hoy:
            siguiente = hoy.replace(day=1) + timedelta(days=32)
            d = _construir(siguiente.year, siguiente.month, dia)
        return d.isoformat() if d else None
    return None


# ---------------------------------------------------------------------
# Horas
# ---------------------------------------------------------------------

_HORA = re.compile(
    r"\b(\d{1,2}|" + "|".join(sorted(NUMEROS, key=len, reverse=True)) + r")"
    r"(?:\s*[:.h]\s*(\d{2}))?"
    r"(\s*y\s*media|\s*y\s*cuarto|\s*menos\s*cuarto)?"
    r"\s*(a\.?\s?m\.?|p\.?\s?m\.?|hrs?\.?|horas)?\b"
)


def hora(texto: str) -> str | None:
    """'las 3', '3:30 pm', '15 hrs', 'siete y media' → HH:MM de 24 horas, o None.

    Regla del horario escolar (igual que en las instrucciones del intérprete): sin
    am/pm, de 1 a 6 es por la tarde y de 7 a 11 por la mañana.
    """
    t = simplificar(texto)
    if "mediodia" in t or "medio dia" in t:
        return "12:00"
    m = _HORA.search(t)
    if m is None:
        return None
    h = _numero(m[1])
    if h is None or h > 23:
        return None
    minutos = int(m[2]) if m[2] else 0
    extra = (m[3] or "").replace(" ", "")
    if extra == "ymedia":
        minutos = 30
    elif extra == "ycuarto":
        minutos = 15
    elif extra == "menoscuarto":
        h, minutos = (h - 1) % 24, 45
    if minutos > 59:
        return None

    sufijo = (m[4] or "").replace(".", "").replace(" ", "")
    tarde = sufijo == "pm" or re.search(r"\bde la (tarde|noche)\b", t)
    manana = sufijo == "am" or re.search(r"\bde la manana\b", t)
    if tarde and h < 12:
        h += 12
    elif manana and h == 12:
        h = 0
    elif not tarde and not manana and 1 <= h <= 6:
        h += 12
    return f"{h:02d}:{minutos:02d}"

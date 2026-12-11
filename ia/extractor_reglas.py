"""Línea base del extractor: expresiones regulares y listas de palabras clave.

Representa la alternativa sin aprendizaje automático. Sirve para medir cuánto
aporta el modelo BETO frente a reglas escritas a mano.
"""

import re

from extractor_comun import normalizar

_MES = r"(?:ene(?:ro)?|feb(?:rero)?|mar(?:zo)?|abr(?:il)?|may(?:o)?|jun(?:io)?|jul(?:io)?|ago(?:sto)?|sep(?:t(?:iembre)?)?|oct(?:ubre)?|nov(?:iembre)?|dic(?:iembre)?)"
_DIA = r"(?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)"
_NUM_HORA = r"(?:\d{1,2}(?::\d{2})?|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
_SUF = r"(?:\s*(?:am|pm|hrs?|h)\b|\s+de\s+la\s+(?:mañana|tarde|noche))?"

PATRONES = [
    ("FECHA", re.compile(rf"\b(?:pasado\s+mañana|mañana(?!\s*$)(?<!de la mañana)|hoy|{_DIA}|\d{{1,2}}\s+de\s+{_MES}|\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?)\b", re.I)),
    ("RANGO", re.compile(rf"\b(?:de|entre)\s+(?:las\s+)?({_NUM_HORA}{_SUF})\s+(?:a|y|hasta)\s+(?:las\s+)?({_NUM_HORA}{_SUF})", re.I)),
    ("HORA_FIN", re.compile(rf"\bhasta\s+(?:las\s+|la\s+)?({_NUM_HORA}{_SUF})", re.I)),
    ("HORA_INICIO", re.compile(rf"\ba\s+(?:las|la)\s+({_NUM_HORA}{_SUF})|\bde\s+las\s+({_NUM_HORA}{_SUF})", re.I)),
    ("DOCENTE", re.compile(r"\b(?:profe(?:sor(?:a)?)?|profa|maestr[oa]|dr(?:a)?\.?|ing\.?|mtr[oa]\.?)\s+([A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)?)", re.I)),
    ("ASIGNATURA", re.compile(r"\b(?:clase|materia|pr[aá]ctica|asignatura)\s+de\s+(?!las?\b|\d)([\wáéíóúñ]+(?:\s+(?:de\s+)?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)*)", re.I)),
    ("UBICACION", re.compile(r"\b(?:lab(?:oratorio)?|sal[oó]n|edificio|aula)\s*\d+|\bbiblioteca\b|\b\d{4}\b", re.I)),
    ("EQUIPO", re.compile(r"\b(?:pc|compu(?:tadora)?|m[aá]quina|equipo|inventario)\s*-?\s*\d+|\b\d{1,3}(?:\.\d{1,3}){3}\b", re.I)),
    ("FALLA_RED", re.compile(r"\b(?:wi-?fi|internet|red|conect\w*|cable de red)\b", re.I)),
    ("FALLA_EQUIPO", re.compile(r"\bno\s+(?:prende|enciende|abre|jala|sirve|funciona)\b|\bse\s+(?:congela|traba|apaga|reinicia)\b|pantalla azul", re.I)),
    ("TRAMITE_BLOQUEO", re.compile(r"\bbloque\w*|\bsuspendid\w*", re.I)),
    ("TRAMITE_CONTRASENA", re.compile(r"\b(?:olvid\w+|perd\w+|no\s+me\s+acuerdo)\b[^.]*?\bcontra(?:seña|sena)?\b|\bcontrase[ñn]a\b", re.I)),
    ("TRAMITE_NUEVA", re.compile(r"\bno\s+tengo\s+(?:correo|cuenta)\b|\b(?:crear|alta|nueva)\b", re.I)),
]


def extraer(texto: str) -> list[dict]:
    """Entidades {inicio, fin, tipo} sin traslapes; gana el primer patrón que reclama un fragmento."""
    ocupado = [False] * len(texto)
    entidades = []

    def tomar(ini: int, fin: int, tipo: str) -> None:
        if ini < fin and not any(ocupado[ini:fin]):
            ocupado[ini:fin] = [True] * (fin - ini)
            entidades.append({"inicio": ini, "fin": fin, "tipo": tipo})

    for tipo, patron in PATRONES:
        for m in patron.finditer(texto):
            if tipo == "RANGO":
                tomar(m.start(1), m.end(1), "HORA_INICIO")
                tomar(m.start(2), m.end(2), "HORA_FIN")
            elif m.lastindex:
                g = next(i for i in range(1, m.lastindex + 1) if m.group(i))
                tomar(m.start(g), m.end(g), tipo)
            else:
                tomar(m.start(), m.end(), tipo)
    # Una sola falla y un solo tipo de trámite: se conserva la primera mención
    vistos, salida = set(), []
    for e in sorted(entidades, key=lambda e: e["inicio"]):
        grupo = "FALLA" if e["tipo"].startswith("FALLA") else "TRAMITE" if e["tipo"].startswith("TRAMITE") else e["tipo"]
        if grupo in ("FALLA", "TRAMITE") and grupo in vistos:
            continue
        vistos.add(grupo)
        salida.append(e)
    return salida


__all__ = ["extraer", "normalizar"]

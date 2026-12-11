"""Pruebas de las reglas de fechas y horas y de la decodificación del extractor propio."""

from datetime import date

import pytest

from app.ia.extractor import Entidad, a_datos, decodificar
from app.ia.normalizar import fecha, hora

LUNES = date(2026, 11, 9)


@pytest.mark.parametrize("texto, esperado", [
    ("hoy", "2026-11-09"),
    ("mañana", "2026-11-10"),
    ("pasado mañana", "2026-11-11"),
    ("el martes", "2026-11-10"),
    ("el lunes", "2026-11-16"),  # dicho en lunes: el de la próxima semana
    ("el jueves", "2026-11-12"),
    ("4 de noviembre", "2026-11-04"),
    ("el cuatro de nov", "2026-11-04"),
    ("20/11", "2026-11-20"),
    ("3/12/2026", "2026-12-03"),
    ("el 20", "2026-11-20"),
    ("el 3", "2026-12-03"),  # ya pasó este mes
    ("1 de enero", "2027-01-01"),
    ("2026-11-12", "2026-11-12"),
    ("cuando se pueda", None),
    ("31 de febrero", None),
])
def test_fecha(texto, esperado):
    assert fecha(texto, LUNES) == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("las 3", "15:00"),  # horario escolar: de 1 a 6 sin am/pm es por la tarde
    ("7", "07:00"),
    ("7 de la mañana", "07:00"),
    ("5 de la tarde", "17:00"),
    ("9 pm", "21:00"),
    ("3:30", "15:30"),
    ("11.30", "11:30"),
    ("15 hrs", "15:00"),
    ("siete y media", "07:30"),
    ("a la una", "13:00"),
    ("mediodía", "12:00"),
    ("8 de la noche", "20:00"),
    ("temprano", None),
    ("25", None),
])
def test_hora(texto, esperado):
    assert hora(texto) == esperado


def test_decodificar_agrupa_bio_y_completa_palabras():
    texto = "lab 5 maquina 22"
    offsets = [(0, 0), (0, 3), (4, 5), (6, 9), (9, 13), (14, 16), (0, 0)]  # "maquina" partida en dos piezas
    etiquetas = ["O", "B-UBICACION", "I-UBICACION", "B-EQUIPO", "O", "I-EQUIPO", "O"]
    ents = decodificar(texto, offsets, etiquetas, [0.9] * len(etiquetas))
    assert [(e.tipo, e.texto) for e in ents] == [("UBICACION", "lab 5"), ("EQUIPO", "maquina"), ("EQUIPO", "22")]
    # Una pieza de palabra marcada a medias se extiende a la palabra completa
    ents = decodificar("compiladores", [(0, 4), (4, 12)], ["B-ASIGNATURA", "O"], [0.8, 0.9])
    assert ents[0].texto == "compiladores"


def test_a_datos_convierte_y_filtra_por_campos_del_servicio():
    esquema = {
        "FECHA": {"campo": "fecha", "tipo": "fecha"},
        "HORA_INICIO": {"campo": "hora_inicio", "tipo": "hora"},
        "ASIGNATURA": {"campo": "asignatura", "tipo": "texto"},
        "FALLA_RED": {"campo": "tipo_falla", "tipo": "opcion", "valor": "red"},
    }
    ents = [
        Entidad("ASIGNATURA", 0, 5, "Redes", 0.9),
        Entidad("FALLA_RED", 0, 5, "Redes", 0.6),
        Entidad("FECHA", 6, 15, "el martes", 0.9),
        Entidad("HORA_INICIO", 16, 25, "temprano", 0.9),  # no se entiende: se omite
    ]
    campos = {"asignatura": "texto", "fecha": "fecha", "hora_inicio": "hora"}
    assert a_datos(ents, esquema, campos, LUNES) == {"asignatura": "Redes", "fecha": "2026-11-10"}

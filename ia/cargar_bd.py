r"""Guarda los conjuntos de datos en la tabla ejemplo_entrenamiento (trazabilidad).

Reemplaza los ejemplos de origen sintético, entrevista y manual; conserva los
que vengan de correos de la UDI o de encuestas.

Uso (desde esta carpeta):  ..\backend\.venv\Scripts\python.exe cargar_bd.py
"""

import csv
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).parent
sys.path.insert(0, str(RAIZ.parent / "backend"))
os.chdir(RAIZ.parent / "backend")

from sqlalchemy import text  # noqa: E402

from app.db import engine  # noqa: E402

ARCHIVOS = {"entrenamiento.csv": "entrenamiento", "prueba.csv": "prueba", "prueba_dificil.csv": "prueba"}


def main() -> None:
    filas = []
    for archivo, conjunto in ARCHIVOS.items():
        with (RAIZ / "datos" / archivo).open(encoding="utf-8") as f:
            filas += [{**r, "conjunto": conjunto} for r in csv.DictReader(f)]

    with engine.begin() as con:
        servicios = dict(con.execute(text("SELECT clave, id FROM servicio")).all())
        con.execute(text("DELETE FROM ejemplo_entrenamiento WHERE origen IN ('sintetico', 'entrevista', 'manual')"))
        con.execute(
            text("INSERT INTO ejemplo_entrenamiento (texto, servicio_id, origen, conjunto) VALUES (:t, :s, :o, :c)"),
            [{"t": r["texto"], "s": servicios.get(r["etiqueta"]), "o": r["origen"], "c": r["conjunto"]} for r in filas],
        )
        resumen = con.execute(text(
            "SELECT conjunto, origen, count(*) FROM ejemplo_entrenamiento GROUP BY 1, 2 ORDER BY 1, 2"
        )).all()
    for conjunto, origen, n in resumen:
        print(f"{conjunto:14} {origen:11} {n}")


if __name__ == "__main__":
    main()

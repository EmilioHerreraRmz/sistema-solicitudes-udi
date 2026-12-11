"""Obtiene los datos que extrae el intérprete Gemini en los conjuntos de prueba del extractor.

Usa las instrucciones y el catálogo del backend. Para darle a Gemini el mismo
contexto que tiene en una conversación, el borrador indica el servicio al que
pertenecen los datos anotados (en una respuesta corta como «lab 5 pc 22» el
asistente ya sabe que se trata de soporte). Respeta el límite gratuito.

Uso:  ..\\backend\\.venv\\Scripts\\python.exe evaluar_extractor_gemini.py
Salida: resultados/extractor_gemini.json (fecha de referencia y datos por frase)
"""

import json  # noqa: F401  (lectura de resultados previos)
import os
import sys
import time
from datetime import date

from extractor_comun import ENTIDADES, RAIZ, cargar, guardar_json, servicio_de

os.chdir(RAIZ.parent / "backend")  # para que el backend lea su .env

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.ia.interprete import GeminiInterprete, IAError  # noqa: E402
from app.services.asistente import borrador_vacio, catalogo_texto, servicios_activos  # noqa: E402

CONJUNTOS = {"prueba": "extractor_prueba.jsonl", "dificil": "extractor_prueba_dificil.jsonl"}
CAMPOS = {m["campo"] for m in ENTIDADES.values()}


def _servicio_v1(entidades: list[dict]) -> str | None:
    """Regla de la primera ejecución (sin campo «servicio» guardado), para saber qué filas repetir."""
    tipos = {e["tipo"] for e in entidades}
    if tipos & {"TRAMITE_BLOQUEO", "TRAMITE_CONTRASENA", "TRAMITE_NUEVA"}:
        return "correo"
    if tipos & {"UBICACION", "EQUIPO", "FALLA_RED", "FALLA_EQUIPO"}:
        return "soporte"
    return "laptop" if tipos else None


def main() -> None:
    """Consulta a Gemini cada mensaje; si ya hay resultados, solo repite los que fallaron
    (p. ej. un 503 del servicio) o cuyo servicio de contexto cambió."""
    s = get_settings()
    ia = GeminiInterprete(s.gemini_api_key, [s.gemini_modelo, *s.gemini_modelos_respaldo], s.gemini_timeout_s)
    with SessionLocal() as db:
        catalogo = catalogo_texto(servicios_activos(db))

    archivo_salida = RAIZ / "resultados" / "extractor_gemini.json"
    previo = json.loads(archivo_salida.read_text(encoding="utf-8")) if archivo_salida.exists() else None
    if previo and previo["hoy"] != date.today().isoformat():
        previo = None  # las fechas relativas («mañana») cambian de un día a otro: se repite todo
    salida = {"hoy": date.today().isoformat(), "conjuntos": {}}
    for nombre, archivo in CONJUNTOS.items():
        filas = []
        anteriores = previo["conjuntos"][nombre] if previo else []
        for i, e in enumerate(cargar(archivo)):
            servicio = servicio_de(e["entidades"])
            ant = anteriores[i] if i < len(anteriores) else None
            if ant and not ant["error"] and ant.get("servicio", _servicio_v1(e["entidades"])) == servicio:
                filas.append({**ant, "servicio": servicio})
                continue
            b = borrador_vacio()
            b["servicio"] = servicio
            for intento in range(3):
                inicio = time.perf_counter()
                try:
                    interp = ia.interpretar(catalogo, b, [], e["texto"])
                    datos = {p.clave: p.valor for p in interp.datos if p.clave in CAMPOS}
                    error = None
                    break
                except IAError as ex:
                    datos, error = {}, str(ex)
                    time.sleep(10 * (intento + 1))
            filas.append({"texto": e["texto"], "servicio": servicio, "datos": datos, "error": error,
                          "ms": round(1000 * (time.perf_counter() - inicio))})
            print(f"{nombre} {i + 1}: {e['texto'][:50]!r} → {datos}{' ERROR ' + error if error else ''}", flush=True)
            time.sleep(4.5)  # ~13 solicitudes por minuto
        salida["conjuntos"][nombre] = filas
    guardar_json("extractor_gemini.json", salida)


if __name__ == "__main__":
    sys.exit(main())

"""Evalúa al intérprete Gemini del asistente con los mismos conjuntos de prueba.

Usa exactamente las instrucciones y el catálogo del backend, así que se ejecuta
con el entorno del backend y respeta el límite gratuito (~13 solicitudes/min).

Uso (desde esta carpeta):  ..\\backend\\.venv\\Scripts\\python.exe evaluar_gemini.py
"""

import csv
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parent
sys.path.insert(0, str(RAIZ.parent / "backend"))
os.chdir(RAIZ.parent / "backend")  # para que el backend lea su .env

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.ia.interprete import GeminiInterprete, IAError  # noqa: E402
from app.services.asistente import borrador_vacio, catalogo_texto, servicios_activos  # noqa: E402

CONJUNTOS = {"prueba": "prueba.csv", "dificil": "prueba_dificil.csv"}
ETIQUETAS = ["correo", "laptop", "soporte", "fuera_alcance"]


def metricas(reales: list[str], predichas: list[str]) -> dict:
    """Exactitud, F1 macro y matriz de confusión (el entorno del backend no tiene scikit-learn)."""
    matriz = [[sum(1 for r, p in zip(reales, predichas) if r == a and p == b) for b in ETIQUETAS] for a in ETIQUETAS]
    f1s = []
    for i in range(len(ETIQUETAS)):
        vp = matriz[i][i]
        fp = sum(matriz[j][i] for j in range(len(ETIQUETAS))) - vp
        fn = sum(matriz[i]) - vp
        f1s.append(2 * vp / (2 * vp + fp + fn) if vp else 0.0)
    return {
        "exactitud": round(sum(r == p for r, p in zip(reales, predichas)) / len(reales), 4),
        "f1_macro": round(sum(f1s) / len(f1s), 4),
        "matriz_confusion": matriz,
    }


def etiqueta(interp) -> str:
    if interp.servicio in ("correo", "laptop", "soporte"):
        return interp.servicio
    return "fuera_alcance"


def main() -> None:
    s = get_settings()
    ia = GeminiInterprete(s.gemini_api_key, [s.gemini_modelo, *s.gemini_modelos_respaldo], s.gemini_timeout_s)
    with SessionLocal() as db:
        catalogo = catalogo_texto(servicios_activos(db))

    resultado = {}
    for nombre, archivo in CONJUNTOS.items():
        with (RAIZ / "datos" / archivo).open(encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        predichas, tiempos = [], []
        for i, fila in enumerate(filas, 1):
            for intento in range(3):
                try:
                    inicio = time.perf_counter()
                    interp = ia.interpretar(catalogo, borrador_vacio(), [], fila["texto"])
                    tiempos.append(time.perf_counter() - inicio)
                    predichas.append(etiqueta(interp))
                    break
                except IAError:
                    print("   sin respuesta, reintento en 30 s")
                    time.sleep(30)
            else:
                raise SystemExit("Gemini no respondió; vuelve a ejecutar más tarde")
            print(f"{nombre} {i}/{len(filas)}", end="\r")
            time.sleep(2.3)  # dos modelos de 15/min cada uno
        m = metricas([f["etiqueta"] for f in filas], predichas)
        tiempos.sort()
        m["ms_mediana"] = round(1000 * tiempos[len(tiempos) // 2], 0)
        m["errores"] = [{"texto": f["texto"], "real": f["etiqueta"], "predicha": p}
                        for f, p in zip(filas, predichas) if f["etiqueta"] != p]
        resultado[nombre] = m
        print(f"\n{nombre}: exactitud={m['exactitud']:.3f} f1_macro={m['f1_macro']:.3f}")

    (RAIZ / "resultados").mkdir(exist_ok=True)
    (RAIZ / "resultados" / "gemini.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

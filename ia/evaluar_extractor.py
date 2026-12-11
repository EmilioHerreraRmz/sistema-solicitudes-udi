"""Compara los extractores: reglas (línea base), BETO (ONNX, como corre en el backend) y Gemini.

Dos niveles de evaluación:
- Entidades: F1 estricto de los fragmentos marcados (solo reglas y BETO, que marcan fragmentos).
- Datos: F1 de los pares (campo, valor) ya convertidos al formato del sistema, que es
  lo que recibe el asistente y permite comparar también con Gemini.

Requiere haber ejecutado exportar_extractor.py y evaluar_extractor_gemini.py.
Uso:  .\\.venv\\Scripts\\python.exe evaluar_extractor.py
Salida: resultados/extractor_comparacion.json y .md
"""

import json
import time
from datetime import date

import numpy as np

import extractor_reglas
from entrenar_extractor import f1_entidades
from extractor_comun import CAMPOS_SERVICIO, RESULTADOS, a_datos, cargar, guardar_json, metricas_datos, servicio_de
from app.ia.extractor import ExtractorOnnx
from exportar_extractor import CONJUNTOS, DESTINO


def main() -> None:
    gemini = json.loads((RESULTADOS / "extractor_gemini.json").read_text(encoding="utf-8"))
    hoy = date.fromisoformat(gemini["hoy"])  # misma fecha de referencia con que respondió Gemini
    beto = ExtractorOnnx(DESTINO)
    beto.extraer("calentamiento")

    resultado, errores = {"hoy": hoy.isoformat()}, []
    for nombre, archivo in CONJUNTOS.items():
        ejemplos = cargar(archivo)
        reales = [e["entidades"] for e in ejemplos]
        # Solo cuentan los campos del servicio de cada mensaje: es lo único que el asistente usa
        # (en un préstamo, el salón mencionado no es un campo y no se registra con ningún modelo)
        campos = [CAMPOS_SERVICIO.get(servicio_de(e["entidades"]), set()) for e in ejemplos]

        def filtrar(lista):
            return [{k: v for k, v in d.items() if k in c} for d, c in zip(lista, campos)]

        datos_reales = filtrar([a_datos(e["texto"], e["entidades"], hoy) for e in ejemplos])

        pred_reglas, pred_beto, t_reglas, t_beto = [], [], [], []
        for e in ejemplos:
            t = time.perf_counter()
            pred_reglas.append(extractor_reglas.extraer(e["texto"]))
            t_reglas.append(time.perf_counter() - t)
            t = time.perf_counter()
            pred_beto.append([{"inicio": x.inicio, "fin": x.fin, "tipo": x.tipo} for x in beto.extraer(e["texto"])])
            t_beto.append(time.perf_counter() - t)

        datos_reglas = filtrar([a_datos(e["texto"], p, hoy) for e, p in zip(ejemplos, pred_reglas)])
        datos_beto = filtrar([a_datos(e["texto"], p, hoy) for e, p in zip(ejemplos, pred_beto)])
        filas_gemini = gemini["conjuntos"][nombre]
        datos_gemini = filtrar([f["datos"] for f in filas_gemini])

        resultado[nombre] = {
            "mensajes": len(ejemplos),
            "entidades": sum(len(r) for r in reales),
            "reglas": {"entidades": f1_entidades(reales, pred_reglas), "datos": metricas_datos(datos_reales, datos_reglas),
                       "ms_mediana": round(1000 * float(np.median(t_reglas)), 3)},
            "beto": {"entidades": f1_entidades(reales, pred_beto), "datos": metricas_datos(datos_reales, datos_beto),
                     "ms_mediana": round(1000 * float(np.median(t_beto)), 2)},
            "gemini": {"datos": metricas_datos(datos_reales, datos_gemini),
                       "ms_mediana": float(np.median([f["ms"] for f in filas_gemini])),
                       "errores_servicio": sum(1 for f in filas_gemini if f["error"])},
        }
        if nombre == "dificil":
            for e, r, a, b, g in zip(ejemplos, datos_reales, datos_reglas, datos_beto, datos_gemini):
                if not (a == r and b == r and g == r):
                    errores.append({"texto": e["texto"], "real": r, "reglas": a, "beto": b, "gemini": g})
    resultado["errores_dificil"] = errores
    guardar_json("extractor_comparacion.json", resultado)

    lineas = [f"# Comparación de extractores (fecha de referencia {hoy})", ""]
    for nombre in CONJUNTOS:
        r = resultado[nombre]
        lineas += [f"## {nombre} ({r['mensajes']} mensajes, {r['entidades']} entidades)", "",
                   "| Modelo | F1 entidades | F1 datos | Precisión datos | Exhaustividad datos | Mensajes exactos | Latencia mediana |",
                   "|---|---|---|---|---|---|---|"]
        for m in ("reglas", "beto", "gemini"):
            x = r[m]
            ent = f"{x['entidades']['f1']:.3f}" if "entidades" in x else "—"
            d = x["datos"]
            lineas.append(f"| {m} | {ent} | {d['micro']['f1']:.3f} | {d['micro']['precision']:.3f} | "
                          f"{d['micro']['exhaustividad']:.3f} | {d['mensajes_exactos']:.1%} | {x['ms_mediana']} ms |")
        lineas += ["", "F1 de datos por campo:", "", "| Campo | Reglas | BETO | Gemini |", "|---|---|---|---|"]
        for campo in sorted(r["beto"]["datos"]["por_campo"]):
            f = [r[m]["datos"]["por_campo"].get(campo, {}).get("f1", 0) for m in ("reglas", "beto", "gemini")]
            lineas.append(f"| {campo} | {f[0]:.3f} | {f[1]:.3f} | {f[2]:.3f} |")
        lineas.append("")
    (RESULTADOS / "extractor_comparacion.md").write_text("\n".join(lineas), encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()

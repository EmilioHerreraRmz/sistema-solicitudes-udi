"""Compara los clasificadores en los conjuntos de prueba y genera el reporte.

Conjuntos:
- prueba.csv: sintético con otras instrucciones + 7 frases reales de la entrevista.
- prueba_dificil.csv: escrito a mano; frases cortas, con jerga y ambiguas entre servicios.

Gemini se evalúa aparte (evaluar_gemini.py, con el entorno del backend) y aquí
solo se leen sus resultados si existen.

Uso:  python evaluar.py
Salida: resultados/comparacion.json y resultados/comparacion.md
"""

import json
import time

import joblib
import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer

from comun import ETIQUETAS, MODELOS, RAIZ, RESULTADOS, cargar, guardar_json, metricas

ONNX = RAIZ.parent / "backend" / "modelos" / "intencion"
CONJUNTOS = {"prueba": "prueba.csv", "dificil": "prueba_dificil.csv"}


def predictor_base():
    modelo = joblib.load(MODELOS / "base.joblib")
    return lambda texto: modelo.predict([texto])[0]


def predictor_beto():
    tokenizador = AutoTokenizer.from_pretrained(MODELOS / "beto-intencion")
    sesion = ort.InferenceSession(str(ONNX / "modelo.onnx"), providers=["CPUExecutionProvider"])

    def predecir(texto):
        enc = tokenizador([texto], truncation=True, max_length=64, return_tensors="np")
        logits = sesion.run(None, {n: enc[n].astype(np.int64) for n in ("input_ids", "attention_mask", "token_type_ids")})[0]
        return ETIQUETAS[int(logits.argmax())]

    return predecir


def evaluar(predecir, filas):
    tiempos, predichas = [], []
    for f in filas:
        inicio = time.perf_counter()
        predichas.append(predecir(f["texto"]))
        tiempos.append(time.perf_counter() - inicio)
    m = metricas([f["etiqueta"] for f in filas], predichas)
    m["ms_mediana"] = round(1000 * float(np.median(tiempos)), 2)
    m["errores"] = [{"texto": f["texto"], "real": f["etiqueta"], "predicha": p}
                    for f, p in zip(filas, predichas) if f["etiqueta"] != p]
    return m


def main() -> None:
    datos = {nombre: cargar(archivo) for nombre, archivo in CONJUNTOS.items()}
    modelos = {"TF-IDF + regresión logística": predictor_base(), "BETO (ONNX, CPU)": predictor_beto()}

    resultados = {}
    for nombre_modelo, predecir in modelos.items():
        predecir("calentamiento")
        resultados[nombre_modelo] = {c: evaluar(predecir, filas) for c, filas in datos.items()}

    gemini = RESULTADOS / "gemini.json"
    if gemini.exists():
        resultados["Gemini (intérprete del asistente)"] = json.loads(gemini.read_text(encoding="utf-8"))

    guardar_json("comparacion.json", resultados)

    lineas = [
        "# Comparación de clasificadores de intención",
        "",
        f"Entrenamiento: {len(cargar('entrenamiento.csv'))} frases sintéticas. "
        f"Prueba: {len(datos['prueba'])} frases (sintéticas + 7 reales de la entrevista). "
        f"Prueba difícil: {len(datos['dificil'])} frases escritas a mano.",
        "",
        "| Modelo | Exactitud prueba | F1 macro prueba | Exactitud difícil | F1 macro difícil | Latencia (ms) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for nombre, r in resultados.items():
        p, d = r["prueba"], r["dificil"]
        lineas.append(
            f"| {nombre} | {p['exactitud']:.1%} | {p['f1_macro']:.3f} | {d['exactitud']:.1%} | {d['f1_macro']:.3f} | "
            f"{d.get('ms_mediana', '—')} |"
        )
    for nombre, r in resultados.items():
        errores = r["dificil"].get("errores", [])
        lineas += ["", f"## Errores de {nombre} en la prueba difícil ({len(errores)})", ""]
        lineas += [f"- «{e['texto']}»: real {e['real']}, predijo {e['predicha']}" for e in errores] or ["- Ninguno"]
    (RESULTADOS / "comparacion.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()

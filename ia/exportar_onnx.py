"""Exporta el BETO entrenado a ONNX para que el backend lo ejecute sin PyTorch.

El backend solo necesita onnxruntime y tokenizers (~30 MB) en lugar de PyTorch
(~3 GB). Se verifica que ONNX dé las mismas predicciones que PyTorch y se mide
la latencia en CPU, que es como corre en el servidor.

Uso:  python exportar_onnx.py
Salida: ../backend/modelos/intencion/ (modelo.onnx, tokenizer.json, etiquetas.json)
"""

import json
import shutil
import time

import numpy as np
import onnxruntime as ort
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from comun import ETIQUETAS, MODELOS, RAIZ, cargar, evaluar_conjuntos, guardar_json, imprimir_resumen

ORIGEN = MODELOS / "beto-intencion"
DESTINO = RAIZ.parent / "backend" / "modelos" / "intencion"
LONGITUD = 64


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    tokenizador = AutoTokenizer.from_pretrained(ORIGEN)
    modelo = AutoModelForSequenceClassification.from_pretrained(ORIGEN).eval()

    ejemplo = tokenizador(["necesito una laptop"], return_tensors="pt")
    nombres = ["input_ids", "attention_mask", "token_type_ids"]
    torch.onnx.export(
        modelo,
        tuple(ejemplo[n] for n in nombres),
        DESTINO / "modelo.onnx",
        input_names=nombres,
        output_names=["logits"],
        dynamic_axes={n: {0: "lote", 1: "secuencia"} for n in nombres} | {"logits": {0: "lote"}},
        opset_version=17,
    )
    tokenizador.save_pretrained(DESTINO / "_tok")
    shutil.copy(DESTINO / "_tok" / "tokenizer.json", DESTINO / "tokenizer.json")
    shutil.rmtree(DESTINO / "_tok")
    (DESTINO / "etiquetas.json").write_text(
        json.dumps({"etiquetas": ETIQUETAS, "longitud": LONGITUD, "base": "dccuchile/bert-base-spanish-wwm-cased"}),
        encoding="utf-8",
    )

    # Verificación: mismas predicciones que PyTorch, uno por uno en CPU
    sesion = ort.InferenceSession(str(DESTINO / "modelo.onnx"), providers=["CPUExecutionProvider"])
    prueba = cargar("prueba.csv")
    predichas_onnx, diferencias, tiempos = [], 0, []
    for fila in prueba:
        enc = tokenizador([fila["texto"]], truncation=True, max_length=LONGITUD, return_tensors="np")
        inicio = time.perf_counter()
        logits = sesion.run(None, {n: enc[n].astype(np.int64) for n in nombres})[0]
        tiempos.append(time.perf_counter() - inicio)
        with torch.no_grad():
            logits_pt = modelo(**{n: torch.from_numpy(enc[n]) for n in nombres}).logits.numpy()
        diferencias += int(logits.argmax() != logits_pt.argmax())
        predichas_onnx.append(ETIQUETAS[int(logits.argmax())])

    resultado = evaluar_conjuntos(prueba, predichas_onnx)
    resultado.update({
        "modelo": "BETO exportado a ONNX (CPU)",
        "ms_por_mensaje": round(1000 * float(np.median(tiempos)), 2),
        "ms_p95": round(1000 * float(np.percentile(tiempos, 95)), 2),
        "diferencias_con_pytorch": diferencias,
        "tamano_mb": round((DESTINO / "modelo.onnx").stat().st_size / 1e6, 1),
    })
    guardar_json("beto_onnx.json", resultado)
    imprimir_resumen("BETO en ONNX (CPU)", resultado)
    print(f"latencia CPU: mediana {resultado['ms_por_mensaje']} ms, p95 {resultado['ms_p95']} ms")
    print(f"predicciones distintas a PyTorch: {diferencias} · tamaño: {resultado['tamano_mb']} MB")
    print(f"exportado en {DESTINO}")


if __name__ == "__main__":
    main()

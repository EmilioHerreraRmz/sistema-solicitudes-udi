"""Exporta el extractor BETO a ONNX, lo cuantiza a 8 bits y lo deja listo para el backend.

Se verifica que ONNX dé las mismas entidades que PyTorch y se adopta el modelo
de 8 bits solo si su F1 de entidades no baja en ninguno de los dos conjuntos de
prueba.

Uso:  .\\.venv\\Scripts\\python.exe exportar_extractor.py
Salida: ../backend/modelos/extractor/ (modelo.onnx, tokenizer.json, etiquetas.json)
"""

import json
import shutil
import time

import numpy as np
import onnxruntime as ort
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import AutoModelForTokenClassification, AutoTokenizer

from entrenar_extractor import BASE, LONGITUD, SALIDA as ORIGEN, f1_entidades
from extractor_comun import ENTIDADES, ETIQUETAS_BIO, RAIZ, cargar, guardar_json
from app.ia.extractor import decodificar

DESTINO = RAIZ.parent / "backend" / "modelos" / "extractor"
FP32 = RAIZ / "modelos" / "extractor_fp32.onnx"
NOMBRES = ["input_ids", "attention_mask", "token_type_ids"]
CONJUNTOS = {"prueba": "extractor_prueba.jsonl", "dificil": "extractor_prueba_dificil.jsonl"}


def medir(ruta, tokenizador) -> dict:
    sesion = ort.InferenceSession(str(ruta), providers=["CPUExecutionProvider"])
    resultado = {}
    for nombre, archivo in CONJUNTOS.items():
        ejemplos, predichas, tiempos = cargar(archivo), [], []
        for e in ejemplos:
            enc = tokenizador([e["texto"]], truncation=True, max_length=LONGITUD, return_offsets_mapping=True, return_tensors="np")
            inicio = time.perf_counter()
            logits = sesion.run(None, {n: enc[n].astype(np.int64) for n in NOMBRES})[0][0]
            tiempos.append(time.perf_counter() - inicio)
            probs = np.exp(logits - logits.max(-1, keepdims=True))
            probs /= probs.sum(-1, keepdims=True)
            ents = decodificar(e["texto"], [tuple(o) for o in enc["offset_mapping"][0]],
                               [ETIQUETAS_BIO[i] for i in probs.argmax(-1)], probs.max(-1))
            predichas.append([{"inicio": x.inicio, "fin": x.fin, "tipo": x.tipo} for x in ents])
        resultado[nombre] = f1_entidades([e["entidades"] for e in ejemplos], predichas)
        resultado[nombre]["ms_mediana"] = round(1000 * float(np.median(tiempos)), 2)
    return resultado


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    tokenizador = AutoTokenizer.from_pretrained(ORIGEN)
    modelo = AutoModelForTokenClassification.from_pretrained(ORIGEN).eval()

    ejemplo = tokenizador(["necesito una laptop el martes de 3 a 5"], return_tensors="pt")
    torch.onnx.export(
        modelo, tuple(ejemplo[n] for n in NOMBRES), FP32,
        input_names=NOMBRES, output_names=["logits"],
        dynamic_axes={n: {0: "lote", 1: "secuencia"} for n in NOMBRES} | {"logits": {0: "lote", 1: "secuencia"}},
        opset_version=17,
    )

    # Verificación: mismas etiquetas por token que PyTorch
    sesion = ort.InferenceSession(str(FP32), providers=["CPUExecutionProvider"])
    diferencias = 0
    for e in cargar(CONJUNTOS["dificil"]):
        enc = tokenizador([e["texto"]], return_tensors="np")
        a = sesion.run(None, {n: enc[n].astype(np.int64) for n in NOMBRES})[0].argmax(-1)
        with torch.no_grad():
            b = modelo(**{n: torch.from_numpy(enc[n]) for n in NOMBRES}).logits.numpy().argmax(-1)
        diferencias += int((a != b).any())
    print(f"frases con alguna etiqueta distinta a PyTorch: {diferencias}")

    original = medir(FP32, tokenizador)
    int8 = DESTINO / "modelo_int8.onnx"
    quantize_dynamic(str(FP32), str(int8), weight_type=QuantType.QInt8)
    cuantizado = medir(int8, tokenizador)

    adoptar = all(cuantizado[c]["f1"] >= original[c]["f1"] for c in CONJUNTOS)
    if adoptar:
        int8.replace(DESTINO / "modelo.onnx")
    else:
        int8.unlink()
        shutil.copy(FP32, DESTINO / "modelo.onnx")
    tamanos = {"fp32_mb": round(FP32.stat().st_size / 1e6, 1), "adoptado_mb": round((DESTINO / "modelo.onnx").stat().st_size / 1e6, 1)}

    tokenizador.save_pretrained(DESTINO / "_tok")
    shutil.copy(DESTINO / "_tok" / "tokenizer.json", DESTINO / "tokenizer.json")
    shutil.rmtree(DESTINO / "_tok")
    (DESTINO / "etiquetas.json").write_text(json.dumps(
        {"entidades": ENTIDADES, "etiquetas_bio": ETIQUETAS_BIO, "longitud": LONGITUD, "base": BASE},
        ensure_ascii=False, indent=2), encoding="utf-8")

    for nombre, r in [("32 bits", original), ("8 bits", cuantizado)]:
        print(f"{nombre}: prueba F1={r['prueba']['f1']:.3f} ({r['prueba']['ms_mediana']} ms) · "
              f"difícil F1={r['dificil']['f1']:.3f} ({r['dificil']['ms_mediana']} ms)")
    print(("Se adopta el modelo de 8 bits" if adoptar else "El F1 bajó: se conserva el de 32 bits") + f" · {tamanos}")
    guardar_json("extractor_cuantizacion.json", {
        "adoptado": "int8" if adoptar else "fp32", "diferencias_con_pytorch": diferencias,
        "fp32": original, "int8": cuantizado, **tamanos,
    })


if __name__ == "__main__":
    main()

"""Ajuste fino de BETO para reconocer entidades (extractor de datos).

Cada token recibe una etiqueta BIO (B-FECHA, I-FECHA, ..., O) a partir de las
posiciones de carácter de las entidades anotadas. Se separa el 10 % del
entrenamiento como validación para elegir la mejor época por F1 de entidades.

Uso:  .\\.venv\\Scripts\\python.exe entrenar_extractor.py
Salida: modelos/beto-extractor/ y resultados/extractor_beto.json
"""

import random
import time

import numpy as np
import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer, get_linear_schedule_with_warmup

from extractor_comun import ETIQUETAS_BIO, RAIZ, cargar, guardar_json
from app.ia.extractor import decodificar

BASE = "dccuchile/bert-base-spanish-wwm-cased"
SALIDA = RAIZ / "modelos" / "beto-extractor"
LONGITUD = 96
LOTE = 16
EPOCAS = 8
TASA = 5e-5
SEMILLA = 42
ID = {e: i for i, e in enumerate(ETIQUETAS_BIO)}


def fijar_semilla() -> None:
    random.seed(SEMILLA)
    np.random.seed(SEMILLA)
    torch.manual_seed(SEMILLA)
    torch.cuda.manual_seed_all(SEMILLA)


def etiquetar(offsets, entidades) -> list[int]:
    """Etiqueta BIO de cada token según la entidad que contiene su primer carácter."""
    salida, anterior = [], None
    for ini, fin in offsets:
        if fin <= ini:
            salida.append(-100)  # tokens especiales: no cuentan en la pérdida
            continue
        ent = next((e for e in entidades if e["inicio"] <= ini < e["fin"]), None)
        if ent is None:
            salida.append(ID["O"])
            anterior = None
        else:
            salida.append(ID[("I-" if anterior is ent else "B-") + ent["tipo"]])
            anterior = ent
    return salida


def lotes(tokenizador, ejemplos, barajar=False):
    indices = list(range(len(ejemplos)))
    if barajar:
        random.shuffle(indices)
    for i in range(0, len(indices), LOTE):
        sel = [ejemplos[j] for j in indices[i:i + LOTE]]
        enc = tokenizador([e["texto"] for e in sel], padding=True, truncation=True, max_length=LONGITUD,
                          return_offsets_mapping=True, return_tensors="pt")
        offsets = enc.pop("offset_mapping").tolist()
        etiquetas = []
        for e, off in zip(sel, offsets):
            etiquetas.append(etiquetar([tuple(o) for o in off], e["entidades"]))
        enc["labels"] = torch.tensor(etiquetas)
        yield enc, offsets, sel


@torch.no_grad()
def predecir(modelo, tokenizador, ejemplos, dispositivo) -> list[list[dict]]:
    modelo.eval()
    salida = []
    for enc, offsets, sel in lotes(tokenizador, ejemplos):
        enc.pop("labels")
        logits = modelo(**{k: v.to(dispositivo) for k, v in enc.items()}).logits.float()
        probs = torch.softmax(logits, -1).cpu().numpy()
        for e, off, p in zip(sel, offsets, probs):
            etiquetas = [ETIQUETAS_BIO[i] for i in p.argmax(-1)]
            ents = decodificar(e["texto"], [tuple(o) for o in off], etiquetas, p.max(-1))
            salida.append([{"inicio": x.inicio, "fin": x.fin, "tipo": x.tipo} for x in ents])
    return salida


def f1_entidades(reales: list[list[dict]], predichas: list[list[dict]]) -> dict:
    """F1 estricto: una entidad cuenta si coinciden tipo, inicio y fin."""
    r = {(i, e["inicio"], e["fin"], e["tipo"]) for i, es in enumerate(reales) for e in es}
    p = {(i, e["inicio"], e["fin"], e["tipo"]) for i, es in enumerate(predichas) for e in es}
    vp = len(r & p)
    prec = vp / len(p) if p else 0.0
    exh = vp / len(r) if r else 0.0
    return {"precision": round(prec, 4), "exhaustividad": round(exh, 4),
            "f1": round(2 * prec * exh / (prec + exh), 4) if prec + exh else 0.0}


def main() -> None:
    fijar_semilla()
    dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"dispositivo: {dispositivo}")

    datos = cargar("extractor_entrenamiento.jsonl")
    random.Random(SEMILLA).shuffle(datos)
    corte = len(datos) // 10
    validacion, entrenamiento = datos[:corte], datos[corte:]

    tokenizador = AutoTokenizer.from_pretrained(BASE)
    modelo = AutoModelForTokenClassification.from_pretrained(
        BASE, num_labels=len(ETIQUETAS_BIO),
        id2label=dict(enumerate(ETIQUETAS_BIO)), label2id=ID,
    ).to(dispositivo)

    pasos = EPOCAS * ((len(entrenamiento) + LOTE - 1) // LOTE)
    optimizador = torch.optim.AdamW(modelo.parameters(), lr=TASA, weight_decay=0.01)
    programa = get_linear_schedule_with_warmup(optimizador, int(0.1 * pasos), pasos)
    escalador = torch.amp.GradScaler(enabled=dispositivo == "cuda")

    mejor_f1, mejor_epoca, historial = -1.0, 0, []
    inicio = time.perf_counter()
    for epoca in range(1, EPOCAS + 1):
        modelo.train()
        perdida_total = 0.0
        for enc, _, _ in lotes(tokenizador, entrenamiento, barajar=True):
            enc = {k: v.to(dispositivo) for k, v in enc.items()}
            with torch.autocast(device_type=dispositivo, dtype=torch.float16, enabled=dispositivo == "cuda"):
                perdida = modelo(**enc).loss
            optimizador.zero_grad()
            escalador.scale(perdida).backward()
            escalador.unscale_(optimizador)
            torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0)
            escalador.step(optimizador)
            escalador.update()
            programa.step()
            perdida_total += perdida.item()

        val = f1_entidades([e["entidades"] for e in validacion], predecir(modelo, tokenizador, validacion, dispositivo))
        historial.append({"epoca": epoca, "perdida": round(perdida_total, 4), "f1_validacion": val["f1"]})
        print(f"época {epoca}: pérdida={perdida_total:.3f}  f1_entidades_validación={val['f1']:.4f}")
        if val["f1"] > mejor_f1:
            mejor_f1, mejor_epoca = val["f1"], epoca
            modelo.save_pretrained(SALIDA)
            tokenizador.save_pretrained(SALIDA)
    segundos = time.perf_counter() - inicio

    modelo = AutoModelForTokenClassification.from_pretrained(SALIDA).to(dispositivo)
    resultado = {
        "modelo": f"BETO ({BASE}) con ajuste fino para reconocimiento de entidades",
        "dispositivo": dispositivo,
        "mejor_epoca": mejor_epoca,
        "historial": historial,
        "segundos_entrenamiento": round(segundos, 1),
        "frases_entrenamiento": len(entrenamiento),
        "frases_validacion": len(validacion),
        "hiperparametros": {"longitud": LONGITUD, "lote": LOTE, "epocas": EPOCAS, "tasa": TASA, "semilla": SEMILLA},
    }
    for nombre in ("extractor_prueba.jsonl", "extractor_prueba_dificil.jsonl"):
        prueba = cargar(nombre)
        resultado[nombre] = f1_entidades([e["entidades"] for e in prueba], predecir(modelo, tokenizador, prueba, dispositivo))
        print(f"{nombre}: {resultado[nombre]}")
    guardar_json("extractor_beto.json", resultado)
    print(f"entrenamiento: {segundos:.0f} s · mejor época: {mejor_epoca}")


if __name__ == "__main__":
    main()

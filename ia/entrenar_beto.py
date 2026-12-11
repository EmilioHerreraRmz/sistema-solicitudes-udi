"""Ajuste fino de BETO (BERT en español de la U. de Chile) para clasificar la intención.

Se separa el 10 % del entrenamiento como validación para elegir la mejor época;
el conjunto de prueba solo se usa al final.

Uso:  python entrenar_beto.py
Salida: modelos/beto-intencion/ (pesos y tokenizador) y resultados/beto.json
"""

import random
import time

import numpy as np
import torch
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from comun import ETIQUETAS, MODELOS, cargar, evaluar_conjuntos, guardar_json, imprimir_resumen

BASE = "dccuchile/bert-base-spanish-wwm-cased"
SALIDA = MODELOS / "beto-intencion"
LONGITUD = 64
LOTE = 16
EPOCAS = 5
TASA = 3e-5
SEMILLA = 42


def fijar_semilla() -> None:
    random.seed(SEMILLA)
    np.random.seed(SEMILLA)
    torch.manual_seed(SEMILLA)
    torch.cuda.manual_seed_all(SEMILLA)


def lotes(tokenizador, textos, etiquetas=None, barajar=False):
    indices = list(range(len(textos)))
    if barajar:
        random.shuffle(indices)
    for i in range(0, len(indices), LOTE):
        sel = indices[i:i + LOTE]
        enc = tokenizador([textos[j] for j in sel], padding=True, truncation=True, max_length=LONGITUD, return_tensors="pt")
        if etiquetas is not None:
            enc["labels"] = torch.tensor([etiquetas[j] for j in sel])
        yield enc


@torch.no_grad()
def predecir(modelo, tokenizador, textos, dispositivo) -> list[int]:
    modelo.eval()
    salida = []
    for enc in lotes(tokenizador, textos):
        enc = {k: v.to(dispositivo) for k, v in enc.items()}
        salida += modelo(**enc).logits.argmax(-1).tolist()
    return salida


def main() -> None:
    fijar_semilla()
    dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"dispositivo: {dispositivo}")

    datos = cargar("entrenamiento.csv")
    textos = [f["texto"] for f in datos]
    y = [ETIQUETAS.index(f["etiqueta"]) for f in datos]
    x_ent, x_val, y_ent, y_val = train_test_split(textos, y, test_size=0.1, stratify=y, random_state=SEMILLA)

    tokenizador = AutoTokenizer.from_pretrained(BASE)
    modelo = AutoModelForSequenceClassification.from_pretrained(
        BASE,
        num_labels=len(ETIQUETAS),
        id2label=dict(enumerate(ETIQUETAS)),
        label2id={e: i for i, e in enumerate(ETIQUETAS)},
    ).to(dispositivo)

    pasos = EPOCAS * ((len(x_ent) + LOTE - 1) // LOTE)
    optimizador = torch.optim.AdamW(modelo.parameters(), lr=TASA, weight_decay=0.01)
    programa = get_linear_schedule_with_warmup(optimizador, int(0.1 * pasos), pasos)
    escalador = torch.amp.GradScaler(enabled=dispositivo == "cuda")

    mejor_f1, mejor_epoca, historial = -1.0, 0, []
    inicio = time.perf_counter()
    for epoca in range(1, EPOCAS + 1):
        modelo.train()
        perdida_total = 0.0
        for enc in lotes(tokenizador, x_ent, y_ent, barajar=True):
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

        f1_val = f1_score(y_val, predecir(modelo, tokenizador, x_val, dispositivo), average="macro")
        historial.append({"epoca": epoca, "perdida": round(perdida_total, 4), "f1_validacion": round(f1_val, 4)})
        print(f"época {epoca}: pérdida={perdida_total:.3f}  f1_validación={f1_val:.4f}")
        if f1_val > mejor_f1:
            mejor_f1, mejor_epoca = f1_val, epoca
            modelo.save_pretrained(SALIDA)
            tokenizador.save_pretrained(SALIDA)
    segundos = time.perf_counter() - inicio

    # Evaluación final con el mejor modelo guardado
    modelo = AutoModelForSequenceClassification.from_pretrained(SALIDA).to(dispositivo)
    prueba = cargar("prueba.csv")
    predichas = [ETIQUETAS[i] for i in predecir(modelo, tokenizador, [f["texto"] for f in prueba], dispositivo)]

    resultado = evaluar_conjuntos(prueba, predichas)
    resultado.update({
        "modelo": f"BETO ({BASE}) con ajuste fino",
        "dispositivo": dispositivo,
        "mejor_epoca": mejor_epoca,
        "historial": historial,
        "segundos_entrenamiento": round(segundos, 1),
        "frases_entrenamiento": len(x_ent),
        "hiperparametros": {"longitud": LONGITUD, "lote": LOTE, "epocas": EPOCAS, "tasa": TASA, "semilla": SEMILLA},
    })
    guardar_json("beto.json", resultado)
    imprimir_resumen("BETO", resultado)
    print(f"entrenamiento: {segundos:.0f} s · mejor época: {mejor_epoca}")


if __name__ == "__main__":
    main()

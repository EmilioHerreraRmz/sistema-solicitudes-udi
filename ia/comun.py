"""Utilidades compartidas por los scripts de entrenamiento y evaluación."""

import csv
import json
from pathlib import Path

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

RAIZ = Path(__file__).parent
DATOS = RAIZ / "datos"
MODELOS = RAIZ / "modelos"
RESULTADOS = RAIZ / "resultados"

# Orden fijo de las clases: es el orden de salida de los modelos
ETIQUETAS = ["correo", "laptop", "soporte", "fuera_alcance"]


def cargar(nombre: str) -> list[dict]:
    with (DATOS / nombre).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def metricas(reales: list[str], predichas: list[str]) -> dict:
    return {
        "exactitud": round(accuracy_score(reales, predichas), 4),
        "f1_macro": round(f1_score(reales, predichas, labels=ETIQUETAS, average="macro", zero_division=0), 4),
        "por_clase": classification_report(reales, predichas, labels=ETIQUETAS, output_dict=True, zero_division=0),
        "matriz_confusion": confusion_matrix(reales, predichas, labels=ETIQUETAS).tolist(),
    }


def evaluar_conjuntos(filas: list[dict], predichas: list[str]) -> dict:
    """Métricas sobre todo el conjunto de prueba y por separado sobre las frases reales de la entrevista."""
    reales = [f["etiqueta"] for f in filas]
    resultado = {"prueba": metricas(reales, predichas)}
    idx = [i for i, f in enumerate(filas) if f["origen"] == "entrevista"]
    if idx:
        resultado["entrevista"] = {
            "exactitud": round(sum(reales[i] == predichas[i] for i in idx) / len(idx), 4),
            "frases": [{"texto": filas[i]["texto"], "real": reales[i], "predicha": predichas[i]} for i in idx],
        }
    return resultado


def guardar_json(nombre: str, datos: dict) -> None:
    RESULTADOS.mkdir(exist_ok=True)
    (RESULTADOS / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def imprimir_resumen(titulo: str, r: dict) -> None:
    p = r["prueba"]
    print(f"\n== {titulo} ==")
    print(f"exactitud={p['exactitud']:.3f}  f1_macro={p['f1_macro']:.3f}", end="")
    if "entrevista" in r:
        print(f"  entrevista={r['entrevista']['exactitud']:.3f}", end="")
    print()
    print("matriz de confusión (filas=real, columnas=predicha):", ETIQUETAS)
    for etiqueta, fila in zip(ETIQUETAS, p["matriz_confusion"]):
        print(f"  {etiqueta:14} {fila}")

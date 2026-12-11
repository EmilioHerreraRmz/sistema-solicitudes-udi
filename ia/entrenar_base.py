"""Línea base: TF-IDF (n-gramas de caracteres y palabras) + regresión logística.

Sirve como punto de comparación para BETO: si un modelo clásico logra casi lo
mismo, el costo del transformer debe justificarse por otros motivos.

Uso:  python entrenar_base.py
"""

import time

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from comun import MODELOS, cargar, evaluar_conjuntos, guardar_json, imprimir_resumen


def main() -> None:
    entrenamiento, prueba = cargar("entrenamiento.csv"), cargar("prueba.csv")

    modelo = Pipeline([
        ("rasgos", FeatureUnion([
            # Los n-gramas de caracteres toleran faltas de ortografía y abreviaturas ("compu", "lap")
            ("caracteres", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, lowercase=True)),
            ("palabras", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, lowercase=True)),
        ])),
        ("clasificador", LogisticRegression(C=10, max_iter=2000, class_weight="balanced")),
    ])

    inicio = time.perf_counter()
    modelo.fit([f["texto"] for f in entrenamiento], [f["etiqueta"] for f in entrenamiento])
    segundos_entrenamiento = time.perf_counter() - inicio

    textos = [f["texto"] for f in prueba]
    inicio = time.perf_counter()
    predichas = [modelo.predict([t])[0] for t in textos]  # uno por uno, como en producción
    ms_por_mensaje = 1000 * (time.perf_counter() - inicio) / len(textos)

    resultado = evaluar_conjuntos(prueba, predichas)
    resultado["modelo"] = "TF-IDF + regresión logística"
    resultado["segundos_entrenamiento"] = round(segundos_entrenamiento, 2)
    resultado["ms_por_mensaje"] = round(ms_por_mensaje, 2)
    resultado["frases_entrenamiento"] = len(entrenamiento)

    MODELOS.mkdir(exist_ok=True)
    joblib.dump(modelo, MODELOS / "base.joblib")
    guardar_json("base.json", resultado)
    imprimir_resumen("Línea base TF-IDF", resultado)
    print(f"entrenamiento: {segundos_entrenamiento:.1f} s · inferencia: {ms_por_mensaje:.2f} ms/mensaje")


if __name__ == "__main__":
    main()

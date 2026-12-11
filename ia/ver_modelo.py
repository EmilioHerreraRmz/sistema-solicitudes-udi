"""Muestra en la terminal los parámetros del clasificador de intención (BETO).

Reúne en un solo lugar la arquitectura, el número de parámetros, los
hiperparámetros del entrenamiento, el modelo que usa el backend y los resultados.
Si se le pasa una frase, la clasifica con el modelo de producción (ONNX int8).

Uso (desde esta carpeta):
    .\\.venv\\Scripts\\python.exe ver_modelo.py
    .\\.venv\\Scripts\\python.exe ver_modelo.py "no puedo entrar a mi correo"
"""

import json
import sys

import numpy as np

from comun import MODELOS, RAIZ, RESULTADOS

PRODUCCION = RAIZ.parent / "backend" / "modelos" / "intencion"


def titulo(texto: str) -> None:
    print(f"\n== {texto} ==")


def fila(nombre: str, valor) -> None:
    print(f"  {nombre:28} {valor}")


def arquitectura() -> None:
    config = json.loads((MODELOS / "beto-intencion" / "config.json").read_text(encoding="utf-8"))
    titulo("Arquitectura")
    fila("Modelo base", config["_name_or_path"])
    fila("Tipo", config["architectures"][0])
    fila("Capas (encoders)", config["num_hidden_layers"])
    fila("Cabezas de atención", config["num_attention_heads"])
    fila("Tamaño oculto", config["hidden_size"])
    fila("Tamaño capa intermedia", config["intermediate_size"])
    fila("Vocabulario", f"{config['vocab_size']:,} tokens")
    fila("Activación", config["hidden_act"])
    fila("Dropout", config["hidden_dropout_prob"])
    fila("Clases", ", ".join(config["id2label"][str(i)] for i in range(len(config["id2label"]))))


def parametros() -> None:
    from transformers import AutoModelForSequenceClassification

    modelo = AutoModelForSequenceClassification.from_pretrained(MODELOS / "beto-intencion")
    grupos = {"Embeddings": 0, "Encoder (12 capas)": 0, "Pooler": 0, "Clasificador (cabeza nueva)": 0}
    for nombre, p in modelo.named_parameters():
        if ".embeddings." in nombre:
            grupos["Embeddings"] += p.numel()
        elif ".encoder." in nombre:
            grupos["Encoder (12 capas)"] += p.numel()
        elif ".pooler." in nombre:
            grupos["Pooler"] += p.numel()
        else:
            grupos["Clasificador (cabeza nueva)"] += p.numel()
    total = sum(grupos.values())
    entrenables = sum(p.numel() for p in modelo.parameters() if p.requires_grad)
    titulo("Parámetros")
    for nombre, n in grupos.items():
        fila(nombre, f"{n:>12,}  ({n / total:6.2%})")
    fila("Total", f"{total:>12,}  (~{total / 1e6:.1f} millones)")
    fila("Entrenables (ajuste fino)", f"{entrenables:>12,}")


def entrenamiento() -> None:
    beto = json.loads((RESULTADOS / "beto.json").read_text(encoding="utf-8"))
    h = beto["hiperparametros"]
    titulo("Entrenamiento (ajuste fino)")
    fila("Longitud máxima", f"{h['longitud']} tokens")
    fila("Tamaño de lote", h["lote"])
    fila("Épocas", h["epocas"])
    fila("Tasa de aprendizaje", f"{h['tasa']} (AdamW, weight decay 0.01)")
    fila("Semilla", h["semilla"])
    fila("Frases de entrenamiento", f"{beto['frases_entrenamiento']} (el otro 10 % se usó para validación)")
    fila("Dispositivo", beto["dispositivo"])
    fila("Duración", f"{beto['segundos_entrenamiento']:.0f} s")
    fila("Mejor época", beto["mejor_epoca"])
    print("  Historial:")
    for e in beto["historial"]:
        print(f"    época {e['epoca']}: pérdida={e['perdida']:<8} F1 validación={e['f1_validacion']}")


def produccion() -> None:
    c = json.loads((RESULTADOS / "cuantizacion.json").read_text(encoding="utf-8"))
    titulo("Modelo en producción (backend)")
    fila("Formato", f"ONNX {c['adoptado']} en backend/modelos/intencion")
    for variante in ("fp32", "int8"):
        v = c[variante]
        fila(
            f"{variante}",
            f"{v['tamano_mb']} MB · exactitud difícil {v['dificil']['exactitud']:.1%} · {v['dificil']['ms_mediana']} ms/frase",
        )


def resultados() -> None:
    comp = json.loads((RESULTADOS / "comparacion.json").read_text(encoding="utf-8"))
    titulo("Comparación (ver resultados/comparacion.md)")
    print(f"  {'Modelo':36} {'Prueba':>8} {'Difícil':>8} {'F1 difícil':>11}")
    for nombre, m in comp.items():
        print(f"  {nombre:36} {m['prueba']['exactitud']:>8.1%} {m['dificil']['exactitud']:>8.1%} {m['dificil']['f1_macro']:>11.3f}")


def clasificar(texto: str) -> None:
    import onnxruntime as ort
    from tokenizers import Tokenizer

    meta = json.loads((PRODUCCION / "etiquetas.json").read_text(encoding="utf-8"))
    tokenizador = Tokenizer.from_file(str(PRODUCCION / "tokenizer.json"))
    tokenizador.enable_truncation(meta["longitud"])
    sesion = ort.InferenceSession(str(PRODUCCION / "modelo.onnx"), providers=["CPUExecutionProvider"])
    enc = tokenizador.encode(texto)
    entradas = {
        "input_ids": np.array([enc.ids], dtype=np.int64),
        "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
        "token_type_ids": np.array([enc.type_ids], dtype=np.int64),
    }
    logits = sesion.run(None, entradas)[0][0]
    probabilidades = np.exp(logits - logits.max())
    probabilidades /= probabilidades.sum()
    titulo(f"Clasificación de «{texto}»")
    fila("Tokens", " ".join(enc.tokens))
    for i in np.argsort(-probabilidades):
        barra = "#" * round(probabilidades[i] * 30)
        print(f"  {meta['etiquetas'][i]:14} {probabilidades[i]:6.1%} {barra}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # acentos y «» en la consola de Windows
    if len(sys.argv) > 1:
        clasificar(" ".join(sys.argv[1:]))
        return
    arquitectura()
    parametros()
    entrenamiento()
    produccion()
    resultados()


if __name__ == "__main__":
    main()

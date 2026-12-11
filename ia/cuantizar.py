"""Cuantiza el modelo ONNX a 8 bits y lo adopta solo si no pierde exactitud.

La cuantización dinámica guarda los pesos en int8 (~4 veces menos espacio) y
suele acelerar la inferencia en CPU. Se compara contra el modelo de 32 bits en
ambos conjuntos de prueba; si la prueba difícil empeora, se conserva el original.

Uso:  python cuantizar.py
"""

import shutil

from onnxruntime.quantization import QuantType, quantize_dynamic

import evaluar
from comun import MODELOS, cargar, guardar_json

ONNX = evaluar.ONNX
FP32 = MODELOS / "modelo_fp32.onnx"


def medir() -> dict:
    predecir = evaluar.predictor_beto()
    predecir("calentamiento")
    return {c: evaluar.evaluar(predecir, cargar(a)) for c, a in evaluar.CONJUNTOS.items()}


def main() -> None:
    if not FP32.exists():
        shutil.copy(ONNX / "modelo.onnx", FP32)
    shutil.copy(FP32, ONNX / "modelo.onnx")
    original = medir()

    quantize_dynamic(str(FP32), str(ONNX / "modelo.onnx"), weight_type=QuantType.QInt8)
    cuantizado = medir()

    tam_original = FP32.stat().st_size / 1e6
    tam_cuantizado = (ONNX / "modelo.onnx").stat().st_size / 1e6
    print(f"{'':12} {'tamaño MB':>10} {'prueba':>8} {'difícil':>8} {'ms':>7}")
    for nombre, r, tam in [("32 bits", original, tam_original), ("8 bits", cuantizado, tam_cuantizado)]:
        print(f"{nombre:12} {tam:10.1f} {r['prueba']['exactitud']:8.1%} {r['dificil']['exactitud']:8.1%} {r['dificil']['ms_mediana']:7.1f}")

    adoptar = cuantizado["dificil"]["exactitud"] >= original["dificil"]["exactitud"] and \
        cuantizado["prueba"]["exactitud"] >= original["prueba"]["exactitud"] - 0.01
    if not adoptar:
        shutil.copy(FP32, ONNX / "modelo.onnx")
    print("Se adopta el modelo de 8 bits" if adoptar else "La exactitud bajó: se conserva el modelo de 32 bits")

    guardar_json("cuantizacion.json", {
        "adoptado": "int8" if adoptar else "fp32",
        "fp32": {"tamano_mb": round(tam_original, 1), **{c: {k: r[k] for k in ("exactitud", "f1_macro", "ms_mediana")} for c, r in original.items()}},
        "int8": {"tamano_mb": round(tam_cuantizado, 1), **{c: {k: r[k] for k in ("exactitud", "f1_macro", "ms_mediana")} for c, r in cuantizado.items()}},
    })


if __name__ == "__main__":
    main()

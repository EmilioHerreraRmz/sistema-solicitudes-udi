"""Calibración del clasificador BETO y análisis del umbral de confianza.

Mide si la confianza de BETO (probabilidad máxima del softmax) corresponde a su
tasa real de aciertos, y cómo cambiarían con el umbral las dos decisiones que lo
usan en el asistente:

- Modo básico: con confianza ≥ umbral se acepta el servicio que predice BETO;
  por debajo, el asistente pregunta cuál servicio necesita.
- Segunda opinión: si BETO contradice a Gemini con confianza ≥ umbral, se pide
  aclaración. Es útil cuando Gemini se equivocó y BETO no; innecesaria cuando
  Gemini tenía razón.

Uso:  .\\.venv\\Scripts\\python.exe calibracion.py
Salida: resultados/calibracion.json
"""

import json

import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer

from comun import ETIQUETAS, MODELOS, RESULTADOS, cargar, guardar_json
from evaluar import CONJUNTOS, ONNX

UMBRALES = [round(u, 2) for u in np.arange(0.50, 1.00, 0.01)]
CORTES = [0.0, 0.8, 0.9, 0.99, 1.0001]  # grupos de confianza para la tabla


def probabilidades(textos: list[str]) -> np.ndarray:
    tokenizador = AutoTokenizer.from_pretrained(MODELOS / "beto-intencion")
    sesion = ort.InferenceSession(str(ONNX / "modelo.onnx"), providers=["CPUExecutionProvider"])
    salida = []
    for t in textos:
        enc = tokenizador([t], truncation=True, max_length=64, return_tensors="np")
        z = sesion.run(None, {n: enc[n].astype(np.int64) for n in ("input_ids", "attention_mask", "token_type_ids")})[0][0]
        p = np.exp(z - z.max())
        salida.append(p / p.sum())
    return np.array(salida)


def ece(confianza: np.ndarray, acierto: np.ndarray, grupos: int = 10) -> float:
    """Error de calibración esperado: promedio ponderado de |exactitud − confianza| por intervalo."""
    bordes = np.linspace(0, 1, grupos + 1)
    total = 0.0
    for a, b in zip(bordes[:-1], bordes[1:]):
        sel = (confianza > a) & (confianza <= b)
        if sel.any():
            total += sel.mean() * abs(acierto[sel].mean() - confianza[sel].mean())
    return float(total)


def predicciones_gemini(nombre: str, filas: list[dict]) -> list[str]:
    """Gemini acierta salvo en los errores que registró evaluar_gemini.py."""
    datos = json.loads((RESULTADOS / "gemini.json").read_text(encoding="utf-8"))[nombre]
    errores = {e["texto"]: e["predicha"] for e in datos["errores"]}
    return [errores.get(f["texto"], f["etiqueta"]) for f in filas]


def main() -> None:
    resultado = {}
    for nombre, archivo in CONJUNTOS.items():
        filas = cargar(archivo)
        p = probabilidades([f["texto"] for f in filas])
        pred = [ETIQUETAS[i] for i in p.argmax(1)]
        conf = p.max(1)
        real = [f["etiqueta"] for f in filas]
        acierto = np.array([a == b for a, b in zip(pred, real)])
        gemini = predicciones_gemini(nombre, filas)

        grupos = []
        for a, b in zip(CORTES[:-1], CORTES[1:]):
            sel = (conf >= a) & (conf < b)
            grupos.append({"desde": a, "hasta": min(b, 1.0), "n": int(sel.sum()),
                           "exactitud": round(float(acierto[sel].mean()), 4) if sel.any() else None,
                           "confianza_media": round(float(conf[sel].mean()), 4) if sel.any() else None})

        basico, segunda = [], []
        for u in UMBRALES:
            sel = conf >= u
            basico.append({"umbral": u, "cobertura": round(float(sel.mean()), 4),
                           "exactitud": round(float(acierto[sel].mean()), 4) if sel.any() else None})
            contradice = [i for i in range(len(filas)) if conf[i] >= u and pred[i] != gemini[i]]
            segunda.append({
                "umbral": u,
                "aclaraciones": len(contradice),
                "utiles": sum(1 for i in contradice if gemini[i] != real[i] and pred[i] == real[i]),
                "innecesarias": sum(1 for i in contradice if gemini[i] == real[i]),
                "ambos_mal": sum(1 for i in contradice if gemini[i] != real[i] and pred[i] != real[i]),
            })

        resultado[nombre] = {
            "frases": len(filas),
            "exactitud": round(float(acierto.mean()), 4),
            "confianza_media": round(float(conf.mean()), 4),
            "ece": round(ece(conf, acierto), 4),
            "grupos": grupos,
            "frases_detalle": [{"texto": f["texto"], "real": r, "beto": b, "confianza": round(float(c), 4), "gemini": g}
                               for f, r, b, c, g in zip(filas, real, pred, conf, gemini)],
            "errores": [{"texto": f["texto"], "real": r, "beto": b, "confianza": round(float(c), 4)}
                        for f, r, b, c, ok in zip(filas, real, pred, conf, acierto) if not ok],
            "modo_basico": basico,
            "segunda_opinion": segunda,
        }
        r = resultado[nombre]
        print(f"\n== {nombre}: {r['frases']} frases · exactitud {r['exactitud']:.3f} · "
              f"confianza media {r['confianza_media']:.3f} · ECE {r['ece']:.3f}")
        for g in grupos:
            print(f"  confianza [{g['desde']:.2f}, {g['hasta']:.2f}): n={g['n']:3}  exactitud={g['exactitud']}")
        print("  errores:", [(e["texto"], e["beto"], e["confianza"]) for e in r["errores"]])
        for u in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99):
            b = next(x for x in basico if x["umbral"] == u)
            s = next(x for x in segunda if x["umbral"] == u)
            print(f"  umbral {u:.2f}: modo básico cobertura={b['cobertura']:.2f} exactitud={b['exactitud']} · "
                  f"aclaraciones={s['aclaraciones']} (útiles {s['utiles']}, innecesarias {s['innecesarias']}, ambos mal {s['ambos_mal']})")
    guardar_json("calibracion.json", resultado)


if __name__ == "__main__":
    main()

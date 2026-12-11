"""Clasificador de intención propio: BETO con ajuste fino, exportado a ONNX.

Se entrena en ../ia (entrenar_beto.py) y se exporta a modelos/intencion
(exportar_onnx.py). Si la carpeta no existe, el asistente funciona solo con Gemini.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, Protocol

import numpy as np

from app.config import get_settings


class Prediccion(NamedTuple):
    etiqueta: str  # clave de servicio o "fuera_alcance"
    confianza: float


class Clasificador(Protocol):
    etiquetas: list[str]  # clases con las que se entrenó

    def predecir(self, texto: str) -> Prediccion: ...


class ClasificadorOnnx:
    def __init__(self, carpeta: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        meta = json.loads((carpeta / "etiquetas.json").read_text(encoding="utf-8"))
        self.etiquetas: list[str] = meta["etiquetas"]
        self._tokenizador = Tokenizer.from_file(str(carpeta / "tokenizer.json"))
        self._tokenizador.enable_truncation(meta["longitud"])
        self._tokenizador.no_padding()
        opciones = ort.SessionOptions()
        opciones.intra_op_num_threads = 2
        self._sesion = ort.InferenceSession(str(carpeta / "modelo.onnx"), opciones, providers=["CPUExecutionProvider"])

    def predecir(self, texto: str) -> Prediccion:
        enc = self._tokenizador.encode(texto)
        entradas = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([enc.type_ids], dtype=np.int64),
        }
        logits = self._sesion.run(None, entradas)[0][0]
        probabilidades = np.exp(logits - logits.max())
        probabilidades /= probabilidades.sum()
        i = int(probabilidades.argmax())
        return Prediccion(self.etiquetas[i], float(probabilidades[i]))


@lru_cache
def _cargar() -> ClasificadorOnnx | None:
    s = get_settings()
    carpeta = Path(s.clasificador_dir)
    if not s.clasificador_activo or not (carpeta / "modelo.onnx").is_file():
        return None
    return ClasificadorOnnx(carpeta)


def get_clasificador() -> Clasificador | None:
    return _cargar()

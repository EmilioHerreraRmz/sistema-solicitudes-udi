"""Extractor de datos propio: BETO con ajuste fino para reconocer entidades, en ONNX.

Marca en el mensaje los fragmentos que corresponden a los datos de un servicio
(fecha, horas, asignatura, docente, ubicación, equipo, tipo de trámite o de
falla). Se entrena en ../ia (entrenar_extractor.py) y se exporta a
modelos/extractor. Si la carpeta no existe, el asistente funciona sin él.

El modelo solo propone fragmentos: normalizar.py los convierte al formato del
campo y app.services.asistente los valida como cualquier otro dato.
"""

import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, Protocol

import numpy as np

from app.config import get_settings
from app.ia import normalizar


class Entidad(NamedTuple):
    tipo: str  # p. ej. "FECHA", "UBICACION"
    inicio: int  # posición de carácter en el texto
    fin: int
    texto: str
    confianza: float


class Extractor(Protocol):
    entidades: dict[str, dict]  # tipo → {"campo", "tipo", "valor"?}

    def extraer(self, texto: str) -> list[Entidad]: ...


def decodificar(texto: str, offsets, etiquetas: list[str], confianzas) -> list[Entidad]:
    """Agrupa las etiquetas BIO de cada token en entidades con sus posiciones de carácter.

    Un I- sin B- previo del mismo tipo inicia una entidad (se tolera ese error del
    modelo). El fragmento se extiende a palabras completas para no cortar una
    palabra entre dos piezas del tokenizador.
    """
    grupos: list[list] = []  # [tipo, inicio, fin, [confianzas]]
    for (ini, fin), etiqueta, conf in zip(offsets, etiquetas, confianzas):
        if fin <= ini:  # tokens especiales
            continue
        if etiqueta == "O":
            continue
        prefijo, tipo = etiqueta.split("-", 1)
        anterior = grupos[-1] if grupos else None
        contiguo = anterior is not None and anterior[0] == tipo and texto[anterior[2]:ini].strip() in ("", "-", ".", ":", "/")
        if prefijo == "I" and contiguo or prefijo == "B" and contiguo and texto[anterior[2]:ini] == "":
            anterior[2] = fin
            anterior[3].append(float(conf))
        else:
            grupos.append([tipo, ini, fin, [float(conf)]])

    entidades = []
    for tipo, ini, fin, confs in grupos:
        while ini > 0 and texto[ini - 1].isalnum():
            ini -= 1
        while fin < len(texto) and texto[fin].isalnum():
            fin += 1
        entidades.append(Entidad(tipo, ini, fin, texto[ini:fin], float(np.mean(confs))))
    return entidades


def a_datos(entidades: list[Entidad], esquema: dict[str, dict], campos: dict[str, str], hoy: date) -> dict[str, str]:
    """Convierte entidades en {clave de campo: valor} para los campos que tiene el servicio.

    `campos` es {clave: tipo} del servicio en curso; una entidad cuyo campo no
    existe en el servicio se ignora. Una fecha u hora que no se entiende se omite
    para que el asistente la vuelva a preguntar.
    """
    datos: dict[str, str] = {}
    for e in entidades:
        meta = esquema.get(e.tipo)
        if meta is None or meta["campo"] not in campos or meta["campo"] in datos:
            continue
        match meta["tipo"]:
            case "fecha":
                valor = normalizar.fecha(e.texto, hoy)
            case "hora":
                valor = normalizar.hora(e.texto)
            case "opcion":
                valor = meta["valor"]
            case _:
                valor = e.texto.strip(" .,;:")
        if valor:
            datos[meta["campo"]] = valor
    return datos


class ExtractorOnnx:
    def __init__(self, carpeta: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        meta = json.loads((carpeta / "etiquetas.json").read_text(encoding="utf-8"))
        self.entidades: dict[str, dict] = meta["entidades"]
        self._etiquetas: list[str] = meta["etiquetas_bio"]
        self._tokenizador = Tokenizer.from_file(str(carpeta / "tokenizer.json"))
        self._tokenizador.enable_truncation(meta["longitud"])
        self._tokenizador.no_padding()
        opciones = ort.SessionOptions()
        opciones.intra_op_num_threads = 2
        self._sesion = ort.InferenceSession(str(carpeta / "modelo.onnx"), opciones, providers=["CPUExecutionProvider"])

    def extraer(self, texto: str) -> list[Entidad]:
        enc = self._tokenizador.encode(texto)
        entradas = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([enc.type_ids], dtype=np.int64),
        }
        logits = self._sesion.run(None, entradas)[0][0]
        probs = np.exp(logits - logits.max(-1, keepdims=True))
        probs /= probs.sum(-1, keepdims=True)
        indices = probs.argmax(-1)
        return decodificar(texto, enc.offsets, [self._etiquetas[i] for i in indices], probs.max(-1))


@lru_cache
def _cargar() -> ExtractorOnnx | None:
    s = get_settings()
    carpeta = Path(s.extractor_dir)
    if not s.extractor_activo or not (carpeta / "modelo.onnx").is_file():
        return None
    return ExtractorOnnx(carpeta)


def get_extractor() -> Extractor | None:
    return _cargar()

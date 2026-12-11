"""Módulo de lenguaje natural del asistente.

El modelo solo convierte texto en datos estructurados (interpretar) o redacta
respuestas a preguntas con la base de conocimiento (responder). Las decisiones
—qué falta, si un dato es válido, a qué área va— las toma app.services.asistente.

La interfaz Interprete permite cambiar de proveedor o sustituir la clasificación
de intención por el modelo propio sin tocar el resto del sistema.
"""

import html
from datetime import date
from typing import Literal, Protocol

from pydantic import BaseModel, Field

TipoMensaje = Literal["solicitud", "pregunta", "confirmar", "corregir", "cancelar", "fuera_alcance", "saludo"]


class ParDato(BaseModel):
    clave: str
    valor: str


class Interpretacion(BaseModel):
    tipo: TipoMensaje
    servicio: str | None = Field(description="Clave del servicio o null")
    confianza: float = Field(ge=0, le=1)
    datos: list[ParDato]
    descripcion: str | None


class ArticuloTexto(BaseModel):
    titulo: str
    contenido: str


class IAError(Exception):
    """El proveedor del modelo no respondió o respondió algo inválido."""


class Interprete(Protocol):
    def interpretar(self, catalogo: str, borrador: dict, historial: list[tuple[str, str]], texto: str) -> Interpretacion: ...

    def responder(self, pregunta: str, articulos: list[ArticuloTexto], historial: list[tuple[str, str]]) -> str: ...


# ---------------------------------------------------------------------
# Instrucciones del modelo
# ---------------------------------------------------------------------

def instrucciones_interpretar(catalogo: str, borrador: dict, hoy: date) -> str:
    return f"""Eres el intérprete del asistente de la Unidad de Informática (UDI) de ESCOM-IPN.
No respondes al usuario: conviertes su ÚLTIMO mensaje en datos estructurados, usando la conversación como contexto.

Servicios disponibles:
{catalogo}

Campo "tipo":
- solicitud: pide un servicio o aporta datos para la solicitud en curso.
- pregunta: pide información (requisitos, procedimientos, estados) sin aportar datos.
- confirmar: acepta el resumen que el asistente acaba de mostrar ("sí", "correcto", "envíala").
- corregir: cambia un dato ya dado o rechaza el resumen.
- cancelar: ya no quiere hacer la solicitud.
- fuera_alcance: pide algo que no corresponde a ninguno de los servicios.
- saludo: solo saluda o agradece.

Campo "servicio": clave del servicio al que se refiere la conversación; null si aún no es claro o no corresponde a ninguno.
Campo "confianza": qué tan seguro estás del servicio, de 0 a 1.

Campo "datos": solo campos del servicio, con sus claves exactas, y solo lo que el usuario dijo explícitamente; no inventes ni supongas.
- Un valor debe ser un dato concreto. Palabras genéricas que solo nombran el campo ("clase", "materia", "profe", "equipo", "laboratorio" sin número ni nombre) NO son valores: omite ese campo.
- fecha: AAAA-MM-DD. Hoy es {hoy.isoformat()} ({_DIAS[hoy.weekday()]}); resuelve "hoy", "mañana", "el lunes".
- hora: HH:MM en 24 horas. Horario escolar: "las 3" o "a las 5" sin am/pm significa 15:00 o 17:00; de 7 a 11 sin am/pm es de mañana.
- opcion: uno de los valores permitidos que se listan.
Nunca incluyas nombre, boleta, correo o teléfono del usuario.
Los datos personales llegan sustituidos por marcadores como [correo 1], [número 1] o [nombre 1]. Si un campo del servicio pide ese dato (por ejemplo, un correo), usa el marcador como valor, copiándolo exactamente.

Campo "descripcion": resumen breve en tercera persona de lo que necesita o del problema, con todo lo dicho hasta ahora; null si no hay información suficiente.

Borrador actual de la solicitud: {borrador}"""


INSTRUCCIONES_RESPONDER = """Eres el asistente virtual de la Unidad de Informática (UDI) de ESCOM-IPN.
Responde la pregunta del usuario en español, de forma amable y en máximo 3 oraciones.
Usa ÚNICAMENTE la información de los artículos. Si la respuesta no está en ellos, dilo y sugiere acudir a la UDI.
No inventes horarios, ubicaciones, requisitos ni plazos. No uses formato Markdown."""

_DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def sin_entidades_html(i: Interpretacion) -> Interpretacion:
    """El modelo a veces escribe los acentos como entidades HTML («C&aacute;lculo»); se decodifican."""
    return i.model_copy(update={
        "datos": [ParDato(clave=p.clave, valor=html.unescape(p.valor)) for p in i.datos],
        "descripcion": html.unescape(i.descripcion) if i.descripcion else i.descripcion,
    })


def transcribir(historial: list[tuple[str, str]]) -> str:
    return "\n".join(f"{'Usuario' if e == 'usuario' else 'Asistente'}: {t}" for e, t in historial)


# ---------------------------------------------------------------------
# Implementación con Gemini
# ---------------------------------------------------------------------

class GeminiInterprete:
    def __init__(self, api_key: str, modelos: list[str], timeout_s: int):
        from google import genai
        from google.genai import errors, types

        self._types = types
        self._errores = errors
        # Sin reintentos internos: ante una cuota agotada se pasa de inmediato al modelo de respaldo
        opciones = types.HttpOptions(timeout=timeout_s * 1000, retry_options=types.HttpRetryOptions(attempts=1))
        self._cliente = genai.Client(api_key=api_key, http_options=opciones)
        self._modelos = modelos  # el primero es el principal; los demás, respaldo por cuota

    def _generar(self, instrucciones: str, contenido: str, esquema=None):
        t = self._types
        config = t.GenerateContentConfig(system_instruction=instrucciones, temperature=0)
        if esquema is not None:
            config.response_mime_type = "application/json"
            config.response_schema = esquema
        motivo = "Se agotó la cuota de todos los modelos configurados"
        for modelo in self._modelos:
            try:
                return self._cliente.models.generate_content(model=modelo, contents=contenido, config=config)
            except self._errores.ClientError as e:
                # 429: este modelo agotó su cuota gratuita; cada modelo tiene la suya
                if e.code == 429:
                    motivo = "Se agotó la cuota de todos los modelos configurados"
                    continue
                # Otro 4xx (solicitud inválida, clave rechazada) fallaría igual con el respaldo
                raise IAError(f"Gemini rechazó la solicitud ({e.code})") from e
            except self._errores.ServerError as e:
                # 5xx: el servicio de este modelo falla o está saturado; el respaldo es independiente
                motivo = f"Gemini no respondió ({e.code})"
            except Exception as e:  # red o tiempo de espera: se intenta con el siguiente modelo
                motivo = f"Gemini no respondió: {type(e).__name__}"
        raise IAError(motivo)

    def interpretar(self, catalogo, borrador, historial, texto) -> Interpretacion:
        contenido = f"Conversación previa:\n{transcribir(historial) or '(ninguna)'}\n\nÚltimo mensaje del usuario:\n{texto}"
        r = self._generar(instrucciones_interpretar(catalogo, borrador, date.today()), contenido, Interpretacion)
        if not isinstance(r.parsed, Interpretacion):
            raise IAError("Gemini devolvió una interpretación inválida")
        return sin_entidades_html(r.parsed)

    def responder(self, pregunta, articulos, historial) -> str:
        base = "\n\n".join(f"## {a.titulo}\n{a.contenido}" for a in articulos)
        contenido = f"Artículos:\n{base}\n\nConversación previa:\n{transcribir(historial)}\n\nPregunta: {pregunta}"
        r = self._generar(INSTRUCCIONES_RESPONDER, contenido)
        if not r.text:
            raise IAError("Gemini devolvió una respuesta vacía")
        return r.text.strip()

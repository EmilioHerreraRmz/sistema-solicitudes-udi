"""Genera el conjunto de datos anotado para el extractor de datos (entidades).

Gemini escribe mensajes y señala qué fragmento corresponde a cada dato. Cada
fragmento se busca literalmente en el mensaje (extractor_comun.alinear); si no
aparece tal cual, el ejemplo se descarta. El conjunto de prueba usa
instrucciones distintas a las de entrenamiento.

Uso:  ..\\backend\\.venv\\Scripts\\python.exe generar_dataset_extractor.py
Salida: datos/extractor_entrenamiento.jsonl y datos/extractor_prueba.jsonl
"""

import json
import random
import sys
import time
from typing import Literal

from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

from extractor_comun import RAIZ, TIPOS, alinear, guardar
from generar_dataset import MODELOS, normalizar


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ.parent / "backend" / ".env", extra="ignore")
    gemini_api_key: str


class Fragmento(BaseModel):
    texto: str
    tipo: Literal[tuple(TIPOS)]  # type: ignore[valid-type]


class Ejemplo(BaseModel):
    texto: str
    fragmentos: list[Fragmento]


class Lote(BaseModel):
    ejemplos: list[Ejemplo]


GUIA = """Tipos de dato que debes señalar (solo si aparecen en el mensaje):
- FECHA: el día, como se escribió: "mañana", "el martes", "4 de noviembre", "el 12", "15/11".
- HORA_INICIO: hora en que empieza la clase o el préstamo: en "de 3 a 5", el "3"; en "a las 7 de la mañana", "7 de la mañana". Si solo hay una hora de clase, es HORA_INICIO.
- HORA_FIN: hora de término o devolución: en "de 3 a 5", el "5"; en "hasta las 6", "6".
- ASIGNATURA: nombre de la materia SIN "clase de" ni "materia de": "Redes", "Bases de Datos", "Cálculo".
- DOCENTE: nombre o apellido del docente SIN "profe", "profesor" ni "maestra": "Martínez", "Ana Ruiz".
- UBICACION: lugar con su número o nombre: "laboratorio 3", "lab 5", "salón 2105", "edificio 2", "biblioteca".
- EQUIPO: identificador del equipo: "PC 12", "compu 14", "máquina 7", "192.168.1.20", "inventario 45321". Nunca la palabra genérica sola ("la compu").
- TRAMITE_BLOQUEO: frase que dice que la cuenta de correo está bloqueada: "me bloquearon la cuenta", "bloqueada".
- TRAMITE_CONTRASENA: frase que dice que olvidó o perdió la contraseña: "olvidé mi contraseña", "no me acuerdo de la contra".
- TRAMITE_NUEVA: frase que pide crear una cuenta o dice que no tiene: "no tengo correo institucional", "crear mi cuenta".
- FALLA_RED: frase que describe una falla de red o internet: "no hay internet", "el WiFi no agarra", "no conecta a la red".
- FALLA_EQUIPO: frase que describe una falla de un equipo o programa: "no prende", "se congela", "no abre el programa".
Reglas: cada fragmento se copia EXACTAMENTE como aparece en el mensaje (mismas letras, sin agregar nada); los fragmentos no se traslapan; si un dato no aparece, no lo inventes. Un mensaje puede no tener ningún dato."""

SERVICIOS = {
    "laptop": "pedir prestada una laptop a la Unidad de Informática para una clase o práctica; pueden mencionar "
              "la asignatura, el docente, el día y el horario (no siempre todos)",
    "soporte": "reportar una falla técnica de red, internet, WiFi, una computadora de laboratorio o un programa; "
               "pueden mencionar el laboratorio o salón y el equipo o su IP (no siempre)",
    "correo": "problemas con el correo institucional del IPN: cuenta bloqueada, contraseña olvidada o crear una cuenta nueva",
}

ESTILOS_ENTRENAMIENTO = [
    "informales, como mensajes de WhatsApp de estudiantes mexicanos, con modismos (compu, lap, profe, no jala, no agarra)",
    "formales, como un correo breve dirigido a la Unidad de Informática",
    "con faltas de ortografía, sin acentos ni puntuación, como se escribe rápido en el celular",
    "con muchos detalles concretos en un solo mensaje (todos los datos posibles)",
    "con pocos datos: solo uno o dos, o ninguno",
    "escritos por docentes o personal administrativo",
]

RESPUESTAS = (
    "respuestas cortas que un usuario da a una pregunta del asistente durante la solicitud, por ejemplo: "
    "'el jueves de 10 a 12', 'Sistemas Operativos con la profa Herrera', 'lab 4 pc 18', 'mañana a las 3', "
    "'es el wifi', 'olvidé la contraseña', 'en el salón 1102'. Varía mucho los datos y la forma"
)
FUERA = (
    "trámites escolares que NO son correo, préstamo de laptop ni fallas técnicas (constancias, becas, "
    "inscripciones, credencial, servicio social), a veces con fechas u horas"
)
PRUEBA = (
    "realistas y variados, que mezclen la petición con contexto irrelevante, prisa, molestia o preguntas "
    "indirectas ('¿será que me pueden...?', 'oigan una duda...'), con los datos en cualquier orden"
)


CRUDOS = RAIZ / "datos" / "_crudos_extractor"


def pedir(cliente, tema: str, estilo: str, cantidad: int, lote: str) -> list[dict]:
    """Pide un lote a Gemini; cada lote se guarda al recibirlo para reanudar si el proceso se interrumpe."""
    archivo = CRUDOS / f"{lote}.json"
    if archivo.exists():
        return json.loads(archivo.read_text(encoding="utf-8"))
    crudos = _pedir(cliente, tema, estilo, cantidad)
    CRUDOS.mkdir(parents=True, exist_ok=True)
    archivo.write_text(json.dumps(crudos, ensure_ascii=False), encoding="utf-8")
    time.sleep(4.5)  # ~13 solicitudes por minuto
    return crudos


def _pedir(cliente, tema: str, estilo: str, cantidad: int) -> list[dict]:
    instrucciones = (
        "Generas datos anotados para entrenar un extractor de datos del asistente de la Unidad de Informática "
        "de la ESCOM del IPN, en México.\n"
        f"Escribe {cantidad} mensajes distintos de usuarios sobre: {tema}.\n"
        f"Los mensajes deben ser {estilo}.\n"
        "Usa nombres de materias de ingeniería en computación e inteligencia artificial, apellidos comunes "
        "inventados, horarios entre 7 y 21 h y números de laboratorio, salón y equipo variados. "
        "No incluyas boletas, correos ni teléfonos.\n\n" + GUIA
    )
    config = types.GenerateContentConfig(temperature=1.0, response_mime_type="application/json", response_schema=Lote)
    for _ in range(3):
        for modelo in MODELOS:
            try:
                r = cliente.models.generate_content(model=modelo, contents=instrucciones, config=config)
                if r.parsed and r.parsed.ejemplos:
                    return [e.model_dump() for e in r.parsed.ejemplos]
            except errors.ClientError as e:
                if e.code != 429:
                    raise
                print(f"   cuota agotada en {modelo}, probando el siguiente")
            except errors.ServerError as e:
                print(f"   {modelo} no disponible ({e.code}), probando el siguiente")
            except Exception as e:  # tiempo de espera agotado o error de red
                print(f"   {modelo} no respondió ({type(e).__name__}), probando el siguiente")
        print("   ningún modelo respondió; reintento en 30 s")
        time.sleep(30)
    raise RuntimeError("Gemini no respondió tras varios intentos")


def anotar(crudos: list[dict], vistos: set[str], descartes: list[int]) -> list[dict]:
    salida = []
    for e in crudos:
        texto = " ".join(e["texto"].split())
        clave = normalizar(texto)
        if not clave or clave in vistos:
            continue
        entidades = alinear(texto, [(f["texto"], f["tipo"]) for f in e["fragmentos"]])
        if entidades is None:
            descartes[0] += 1
            continue
        vistos.add(clave)
        salida.append({"texto": texto, "entidades": entidades, "origen": "sintetico"})
    return salida


def main() -> None:
    # Tiempo máximo por solicitud: un lote de 40 ejemplos tarda menos de 2 minutos
    opciones = types.HttpOptions(timeout=180_000, retry_options=types.HttpRetryOptions(attempts=1))
    cliente = genai.Client(api_key=Config().gemini_api_key, http_options=opciones)
    vistos: set[str] = set()
    descartes = [0]

    prueba: list[dict] = []
    nombres = [*SERVICIOS, "respuestas", "fuera"]
    for nombre, (tema, n) in zip(nombres, [*[(t, 40) for t in SERVICIOS.values()], (RESPUESTAS, 40), (FUERA, 20)]):
        print(f"prueba · {nombre}", flush=True)
        estilo = PRUEBA if tema in SERVICIOS.values() else "variados"
        prueba += anotar(pedir(cliente, tema, estilo, n, f"prueba_{nombre}"), vistos, descartes)

    entrenamiento: list[dict] = []
    for servicio, tema in SERVICIOS.items():
        for i, estilo in enumerate(ESTILOS_ENTRENAMIENTO):
            print(f"entrenamiento · {servicio} · estilo {i + 1}", flush=True)
            entrenamiento += anotar(pedir(cliente, tema, estilo, 40, f"ent_{servicio}_{i}"), vistos, descartes)
    for i in range(3):
        print(f"entrenamiento · respuestas cortas {i + 1}", flush=True)
        entrenamiento += anotar(pedir(cliente, RESPUESTAS, "muy variadas", 40, f"ent_respuestas_{i}"), vistos, descartes)
    for i in range(3):
        print(f"entrenamiento · fuera de alcance {i + 1}", flush=True)
        entrenamiento += anotar(pedir(cliente, FUERA, "variados", 40, f"ent_fuera_{i}"), vistos, descartes)

    random.Random(42).shuffle(entrenamiento)
    guardar("extractor_entrenamiento.jsonl", entrenamiento)
    guardar("extractor_prueba.jsonl", prueba)
    n_ent = sum(len(e["entidades"]) for e in entrenamiento)
    print(f"\nentrenamiento: {len(entrenamiento)} mensajes, {n_ent} entidades · prueba: {len(prueba)} mensajes")
    print(f"descartados por anotación que no aparece en el texto: {descartes[0]}")


if __name__ == "__main__":
    sys.exit(main())

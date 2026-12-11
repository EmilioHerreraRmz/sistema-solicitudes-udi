"""Genera el conjunto de datos sintético para el clasificador de intención.

Mientras la UDI entrega el histórico de correos, se generan frases con Gemini
en varios estilos de redacción. El conjunto de prueba usa instrucciones
distintas a las de entrenamiento, y las frases reales de la entrevista con la
UDI se reservan solo para prueba.

Uso:  python generar_dataset.py
Salida: datos/entrenamiento.csv y datos/prueba.csv (texto, etiqueta, origen)
"""

import csv
import random
import sys
import time
import unicodedata
from pathlib import Path

from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).parent
DATOS = RAIZ / "datos"


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ.parent / "backend" / ".env", extra="ignore")
    gemini_api_key: str


ETIQUETAS = {
    "correo": "problemas con el correo institucional del IPN (@alumno.ipn.mx o @ipn.mx): cuenta bloqueada, "
              "contraseña olvidada, no puede entrar, no le llega el código de verificación, o necesita que le creen la cuenta",
    "laptop": "pedir prestada una laptop o computadora portátil a la Unidad de Informática para usarla en una clase o "
              "práctica dentro de la escuela",
    "soporte": "reportar una falla técnica: no hay internet o WiFi, la red del laboratorio no conecta, una computadora "
               "del laboratorio no enciende o se congela, o un programa de la materia no abre",
    "fuera_alcance": "cualquier otro trámite o pregunta escolar que NO sea correo institucional, préstamo de laptop ni "
                     "falla técnica: inscripciones, constancias, becas, calificaciones, horarios, servicio social, "
                     "biblioteca, cafetería, copias, reposición de credencial, apartar un laboratorio completo para un "
                     "grupo, impresoras, trámites de titulación",
}

ESTILOS_ENTRENAMIENTO = [
    "informales, como mensajes de WhatsApp de estudiantes mexicanos, con modismos (compu, lap, profe, no jala, no agarra)",
    "formales, como el inicio de un correo dirigido a la Unidad de Informática, de una o dos oraciones",
    "muy cortos, de 2 a 6 palabras, sin saludo ni contexto",
    "con faltas de ortografía, sin acentos ni signos de puntuación, como se escribe rápido en el celular",
    "con detalles concretos: horarios, nombres de materias, números de laboratorio o de equipo, fechas",
    "escritos por docentes o personal administrativo de la escuela",
]

ESTILO_PRUEBA = (
    "realistas y variados en longitud, que mezclen la petición con contexto irrelevante, prisa o molestia, "
    "o que la planteen como pregunta indirecta ('¿será que me pueden...?', 'oigan, una duda...')"
)

# Frases reales que la UDI reportó en la entrevista (solo para prueba)
ENTREVISTA = [
    ("No puedo entrar a mi correo", "correo"),
    ("Se me olvidó mi contraseña", "correo"),
    ("Necesito una compu para mi clase de las 3", "laptop"),
    ("No me conecta la red del laboratorio", "soporte"),
    ("El WiFi no agarra", "soporte"),
    ("La lap no prende", "soporte"),
    ("No abre el software de la materia", "soporte"),
]

MODELOS = ["gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"]


class Frases(BaseModel):
    frases: list[str]


def generar(cliente, etiqueta: str, estilo: str, cantidad: int) -> list[str]:
    instrucciones = (
        "Generas datos para entrenar un clasificador de intención del asistente de la Unidad de Informática "
        "de la Escuela Superior de Cómputo (ESCOM) del IPN, en México.\n"
        f"Escribe {cantidad} mensajes distintos que un usuario enviaría al asistente sobre: {ETIQUETAS[etiqueta]}.\n"
        f"Los mensajes deben ser {estilo}.\n"
        "Varía el vocabulario y la estructura; no repitas plantillas. No incluyas nombres reales, boletas, "
        "correos ni teléfonos. Escribe solo el texto de cada mensaje."
    )
    config = types.GenerateContentConfig(
        temperature=1.0, response_mime_type="application/json", response_schema=Frases
    )
    for ronda in range(3):
        for modelo in MODELOS:
            try:
                r = cliente.models.generate_content(model=modelo, contents=instrucciones, config=config)
                if r.parsed and r.parsed.frases:
                    return [f.strip() for f in r.parsed.frases if f.strip()]
            except errors.ClientError as e:
                if e.code != 429:
                    raise
                print(f"   cuota agotada en {modelo}, probando el siguiente")
            except errors.ServerError as e:
                print(f"   {modelo} no disponible ({e.code}), probando el siguiente")
        print("   ningún modelo respondió; reintento en 30 s")
        time.sleep(30)
    raise RuntimeError("Gemini no respondió tras varios intentos; vuelve a ejecutar más tarde")


def normalizar(texto: str) -> str:
    sin_acentos = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in sin_acentos).split())


def guardar(ruta: Path, filas: list[tuple[str, str, str]]) -> None:
    with ruta.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["texto", "etiqueta", "origen"])
        w.writerows(filas)


def main() -> None:
    DATOS.mkdir(exist_ok=True)
    cliente = genai.Client(api_key=Config().gemini_api_key)
    pausa = 4.5  # ~13 solicitudes por minuto, bajo el límite gratuito de 15

    prueba: list[tuple[str, str, str]] = [(t, e, "entrevista") for t, e in ENTREVISTA]
    for etiqueta in ETIQUETAS:
        print(f"prueba · {etiqueta}")
        prueba += [(t, etiqueta, "sintetico") for t in generar(cliente, etiqueta, ESTILO_PRUEBA, 30)]
        time.sleep(pausa)

    vistos = {normalizar(t) for t, _, _ in prueba}
    entrenamiento: list[tuple[str, str, str]] = []
    for etiqueta in ETIQUETAS:
        for estilo in ESTILOS_ENTRENAMIENTO:
            print(f"entrenamiento · {etiqueta} · {estilo[:40]}...")
            for texto in generar(cliente, etiqueta, estilo, 40):
                clave = normalizar(texto)
                if clave and clave not in vistos:  # sin duplicados ni fugas hacia prueba
                    vistos.add(clave)
                    entrenamiento.append((texto, etiqueta, "sintetico"))
            time.sleep(pausa)

    # Quita duplicados internos de prueba
    unicos, claves = [], set()
    for fila in prueba:
        if normalizar(fila[0]) not in claves:
            claves.add(normalizar(fila[0]))
            unicos.append(fila)

    random.Random(42).shuffle(entrenamiento)
    guardar(DATOS / "entrenamiento.csv", entrenamiento)
    guardar(DATOS / "prueba.csv", unicos)

    print(f"\nentrenamiento: {len(entrenamiento)} frases · prueba: {len(unicos)} frases")
    for etiqueta in ETIQUETAS:
        n_e = sum(1 for _, e, _ in entrenamiento if e == etiqueta)
        n_p = sum(1 for _, e, _ in unicos if e == etiqueta)
        print(f"  {etiqueta:14} entrenamiento={n_e:4}  prueba={n_p:3}")


if __name__ == "__main__":
    sys.exit(main())

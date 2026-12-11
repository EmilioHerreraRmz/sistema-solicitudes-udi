"""Oculta los datos personales antes de enviarlos al modelo de lenguaje (RNF-02).

Antes de cada llamada, los correos, los números largos (boleta, teléfono, número de
empleado) y el nombre del usuario se sustituyen por marcadores como «[correo 1]».
El modelo trabaja con los marcadores, y al recibir su respuesta se restituyen los
valores reales, de modo que el asistente funciona igual sin que esos datos salgan
del servidor. Los marcadores solo valen dentro de una llamada.
"""

import re

from app.ia.interprete import ArticuloTexto, Interpretacion, Interprete, ParDato
from app.models import Usuario

_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# 8 o más dígitos, con espacios o guiones opcionales: boletas, teléfonos y números de empleado.
# Las fechas y horas tienen menos dígitos seguidos o usan otros separadores.
_NUMERO = re.compile(r"(?<![\d\w])\d(?:[ -]?\d){7,}(?![\d\w])")
_MARCADOR = re.compile(r"\[(?:correo|número|nombre|dato) \d+\]")


class Ocultador:
    def __init__(self, nombres: list[str], exactos: list[str]):
        # Palabras del nombre con 3 letras o más («de», «la» no identifican a nadie)
        palabras = {p for n in nombres for p in n.split() if len(p) >= 3}
        self._nombre = (
            re.compile(r"\b(" + "|".join(map(re.escape, sorted(palabras, key=len, reverse=True))) + r")\b", re.I)
            if palabras else None
        )
        self._exactos = sorted({e for e in exactos if e and len(e) >= 4}, key=len, reverse=True)
        self._por_valor: dict[str, str] = {}
        self._por_marcador: dict[str, str] = {}

    def _marcador(self, tipo: str, valor: str) -> str:
        clave = valor.lower()
        if clave not in self._por_valor:
            n = sum(1 for m in self._por_marcador if m.startswith(f"[{tipo} ")) + 1
            marcador = f"[{tipo} {n}]"
            self._por_valor[clave] = marcador
            self._por_marcador[marcador] = valor
        return self._por_valor[clave]

    def ocultar(self, texto: str) -> str:
        if not texto:
            return texto
        for valor in self._exactos:
            texto = re.sub(re.escape(valor), lambda m: self._marcador("dato", m.group(0)), texto, flags=re.I)
        texto = _CORREO.sub(lambda m: self._marcador("correo", m.group(0)), texto)
        texto = _NUMERO.sub(self._numero, texto)
        if self._nombre:
            texto = self._nombre.sub(lambda m: self._marcador("nombre", m.group(0)), texto)
        return texto

    def _numero(self, m: re.Match) -> str:
        valor = m.group(0)
        digitos = sum(c.isdigit() for c in valor)
        # Con separadores se exigen 10 dígitos (teléfono), para no tocar fechas como 2026-11-04
        if valor.isdigit() or digitos >= 10:
            return self._marcador("número", valor)
        return valor

    def ocultar_todo(self, valor):
        """Oculta las cadenas dentro de diccionarios y listas (el borrador)."""
        if isinstance(valor, str):
            return self.ocultar(valor)
        if isinstance(valor, dict):
            return {k: self.ocultar_todo(v) for k, v in valor.items()}
        if isinstance(valor, list):
            return [self.ocultar_todo(v) for v in valor]
        return valor

    def revelar(self, texto: str | None) -> str | None:
        if not texto:
            return texto
        return _MARCADOR.sub(lambda m: self._por_marcador.get(m.group(0), m.group(0)), texto)


class InterpreteConPrivacidad:
    """Envuelve un Interprete y oculta los datos personales del usuario en cada llamada."""

    def __init__(self, ia: Interprete, usuario: Usuario):
        self._ia = ia
        self._nombres = [usuario.nombre or ""]
        self._exactos = [usuario.correo, usuario.correo_institucional, usuario.boleta_empleado, usuario.telefono]

    def _ocultador(self) -> Ocultador:
        return Ocultador(self._nombres, self._exactos)

    def interpretar(self, catalogo: str, borrador: dict, historial: list[tuple[str, str]], texto: str) -> Interpretacion:
        o = self._ocultador()
        r = self._ia.interpretar(
            catalogo, o.ocultar_todo(borrador), [(e, o.ocultar(t)) for e, t in historial], o.ocultar(texto)
        )
        return r.model_copy(update={
            "datos": [ParDato(clave=p.clave, valor=o.revelar(p.valor)) for p in r.datos],
            "descripcion": o.revelar(r.descripcion),
        })

    def responder(self, pregunta: str, articulos: list[ArticuloTexto], historial: list[tuple[str, str]]) -> str:
        # Los artículos son públicos y se envían sin cambios
        o = self._ocultador()
        return o.revelar(self._ia.responder(o.ocultar(pregunta), articulos, [(e, o.ocultar(t)) for e, t in historial]))

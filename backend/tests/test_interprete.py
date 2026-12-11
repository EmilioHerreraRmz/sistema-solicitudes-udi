"""Respaldo entre modelos de Gemini cuando uno agota su cuota gratuita (sin llamar a la API)."""

import pytest
from google.genai import errors

from app.ia.interprete import GeminiInterprete, IAError


class ModelosFalsos:
    def __init__(self, sin_cuota: set[str], otro_error: int | None = None):
        self.sin_cuota = sin_cuota
        self.otro_error = otro_error
        self.llamados: list[str] = []

    def generate_content(self, model, contents, config):
        self.llamados.append(model)
        if self.otro_error:
            raise errors.ClientError(self.otro_error, {"error": {"message": "x", "status": "x"}})
        if model in self.sin_cuota:
            raise errors.ClientError(429, {"error": {"message": "cuota", "status": "RESOURCE_EXHAUSTED"}})
        return f"respuesta de {model}"


def interprete(modelos_falsos) -> GeminiInterprete:
    ia = GeminiInterprete("clave-falsa", ["principal", "respaldo"], 5)
    ia._cliente = type("Cliente", (), {"models": modelos_falsos})()
    return ia


def test_usa_el_principal_si_tiene_cuota():
    falsos = ModelosFalsos(sin_cuota=set())
    assert interprete(falsos)._generar("i", "c") == "respuesta de principal"
    assert falsos.llamados == ["principal"]


def test_pasa_al_respaldo_si_el_principal_agota_cuota():
    falsos = ModelosFalsos(sin_cuota={"principal"})
    assert interprete(falsos)._generar("i", "c") == "respuesta de respaldo"
    assert falsos.llamados == ["principal", "respaldo"]


def test_error_si_todos_agotan_cuota():
    with pytest.raises(IAError, match="cuota"):
        interprete(ModelosFalsos(sin_cuota={"principal", "respaldo"}))._generar("i", "c")


class ModelosQueFallan(ModelosFalsos):
    """El principal falla con el error indicado; el respaldo responde."""

    def __init__(self, error: Exception):
        super().__init__(sin_cuota=set())
        self.error = error

    def generate_content(self, model, contents, config):
        self.llamados.append(model)
        if model == "principal":
            raise self.error
        return f"respuesta de {model}"


@pytest.mark.parametrize("error", [
    errors.ServerError(503, {"error": {"message": "saturado", "status": "UNAVAILABLE"}}),
    TimeoutError("sin respuesta"),
])
def test_pasa_al_respaldo_si_el_principal_falla_o_no_responde(error):
    falsos = ModelosQueFallan(error)
    assert interprete(falsos)._generar("i", "c") == "respuesta de respaldo"
    assert falsos.llamados == ["principal", "respaldo"]


def test_error_si_ningun_modelo_responde():
    falsos = ModelosQueFallan(TimeoutError("sin respuesta"))
    falsos.generate_content = lambda model, contents, config: (_ for _ in ()).throw(TimeoutError())
    with pytest.raises(IAError, match="no respondió"):
        interprete(falsos)._generar("i", "c")


def test_otros_errores_no_usan_respaldo():
    falsos = ModelosFalsos(sin_cuota=set(), otro_error=400)
    with pytest.raises(IAError):
        interprete(falsos)._generar("i", "c")
    assert falsos.llamados == ["principal"]


def test_decodifica_entidades_html_en_la_interpretacion():
    from app.ia.interprete import Interpretacion, ParDato, sin_entidades_html

    i = Interpretacion(tipo="solicitud", servicio="laptop", confianza=0.9,
                       datos=[ParDato(clave="asignatura", valor="C&aacute;lculo")], descripcion="Clase de C&aacute;lculo")
    r = sin_entidades_html(i)
    assert r.datos[0].valor == "Cálculo" and r.descripcion == "Clase de Cálculo"

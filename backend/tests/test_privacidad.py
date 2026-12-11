"""Los datos personales se ocultan antes de llegar al modelo externo (RNF-02)."""

import re

import pytest

from app.config import get_settings
from app.ia.clasificador import get_clasificador
from app.ia.extractor import get_extractor
from app.ia.interprete import Interpretacion, ParDato
from app.ia.privacidad import Ocultador
from app.main import app
from app.routers.conversaciones import get_ia
from tests.conftest import ALUMNO, EXTERNO, entrar

PERSONAL = "juan.perez99@gmail.com"
JPG = b"\xff\xd8\xff\xe0" + b"0" * 200


# --- Ocultador ---------------------------------------------------------

def test_oculta_correos_numeros_y_nombre():
    o = Ocultador(["Emilio Herrera Ramírez"], ["2021630123", "5512345678"])
    texto = o.ocultar("Soy Emilio herrera, boleta 2021630123, cel 55 1234 5678, correo emilio@gmail.com")
    assert "Emilio" not in texto and "herrera" not in texto
    assert "2021630123" not in texto and "1234" not in texto and "@" not in texto
    assert o.revelar(texto) == "Soy Emilio herrera, boleta 2021630123, cel 55 1234 5678, correo emilio@gmail.com"


def test_conserva_fechas_horas_y_salones():
    o = Ocultador(["Ana López"], [])
    texto = "el 2026-11-04 de 15:00 a 17:00 en el salón 2105, laboratorio 3"
    assert o.ocultar(texto) == texto


def test_mismo_valor_mismo_marcador_en_toda_la_llamada():
    o = Ocultador([], [])
    a = o.ocultar("escribe a x@y.com")
    b = o.ocultar_todo({"datos": {"correo_alterno": "X@Y.com"}, "otro": ["z@w.mx"]})
    assert a == "escribe a [correo 1]"
    assert b == {"datos": {"correo_alterno": "[correo 1]"}, "otro": ["[correo 2]"]}


def test_marcador_desconocido_se_deja_igual():
    assert Ocultador([], []).revelar("[correo 7] y texto") == "[correo 7] y texto"


# --- En el asistente ---------------------------------------------------

class IAQueRegistra:
    """Guarda lo que recibiría Gemini y usa los marcadores que encuentra, como haría el modelo."""

    def __init__(self):
        self.recibido: list[str] = []
        self.cola: list[dict] = []

    def interpretar(self, catalogo, borrador, historial, texto):
        self.recibido.append(f"{borrador}\n{historial}\n{texto}")
        paso = self.cola.pop(0)
        datos = dict(paso.get("datos", {}))
        marcador = re.search(r"\[correo \d+\]", texto)
        if paso.get("correo_alterno") and marcador:
            datos["correo_alterno"] = marcador.group(0)
        return Interpretacion(tipo="solicitud", servicio="correo", confianza=0.9,
                              datos=[ParDato(clave=k, valor=v) for k, v in datos.items()],
                              descripcion=paso.get("descripcion"))

    def responder(self, pregunta, articulos, historial):
        self.recibido.append(f"{pregunta}\n{historial}")
        return "ok"


@pytest.fixture
def ia(client, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "almacen_dir", str(tmp_path))
    registra = IAQueRegistra()
    app.dependency_overrides[get_ia] = lambda: registra
    app.dependency_overrides[get_clasificador] = lambda: None
    app.dependency_overrides[get_extractor] = lambda: None
    return registra


def enviar(client, h, conv_id, texto):
    r = client.post(f"/conversaciones/{conv_id}/mensajes", json={"texto": texto}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_correos_del_perfil_y_del_usuario_no_llegan_al_modelo(client, ia):
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    ia.cola += [
        {"datos": {"tipo_tramite": "bloqueo"}, "descripcion": "Cuenta de correo bloqueada"},
        {"correo_alterno": True},
        {},
    ]
    enviar(client, h, conv["id"], "no puedo entrar a mi correo, está bloqueado")
    # El borrador ya tiene la cuenta institucional, tomada del perfil
    enviar(client, h, conv["id"], f"mándalo a {PERSONAL}")
    r = client.post(f"/conversaciones/{conv['id']}/evidencias", files={"archivo": ("ine.jpg", JPG)}, headers=h)
    assert r.status_code == 201, r.text
    resumen = r.json()["mensajes"][-1]["contenido"]
    # El modelo recibió un marcador, pero la solicitud guarda los valores reales
    assert "Revisa tu solicitud" in resumen and PERSONAL in resumen and ALUMNO in resumen
    # Este mensaje lleva en el historial el resumen con ambos correos
    enviar(client, h, conv["id"], "ok")

    assert len(ia.recibido) == 3
    for enviado in ia.recibido:
        assert "@" not in enviado, enviado


def test_cuenta_personal_no_envia_su_correo(client, ia):
    h = entrar(client, EXTERNO)
    conv = client.post("/conversaciones", headers=h).json()
    ia.cola += [{"datos": {"tipo_tramite": "contrasena"}, "descripcion": "Olvidó la contraseña"}, {}]
    enviar(client, h, conv["id"], "olvidé mi contraseña del correo institucional")
    enviar(client, h, conv["id"], "sí")
    for enviado in ia.recibido:
        assert "@" not in enviado, enviado

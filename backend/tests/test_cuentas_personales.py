"""Acceso con cuenta personal de Google: quien no puede entrar a su correo del IPN."""

import pytest

from app.config import get_settings
from tests.conftest import ADMIN, ALUMNO, EXTERNO, PRESTAMOS, entrar
from tests.test_api import LAPTOP
from tests.test_asistente import JPG, conversar, conversar_en, ia, interp, subir, ultimo  # noqa: F401
from tests.test_google_sso import claims, google  # noqa: F401

CORREO = {"servicio": "correo", "descripcion": "Mi cuenta está bloqueada desde ayer.", "datos": {"tipo_tramite": "bloqueo"}}


def login_google(client, google, token, datos):
    google[token] = datos
    r = client.post("/auth/google", json={"credencial": token})
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------------
# Registro y perfil
# ---------------------------------------------------------------------

def test_gmail_entra_como_solicitante_sin_verificar(client, google):
    u = login_google(client, google, "t", claims("g-500", "alguien@gmail.com", "Alguien"))["usuario"]
    assert u["rol"] == "solicitante" and u["acceso_institucional"] is False and u["cuenta_verificada"] is False


def test_perfil_personal_exige_correo_institucional_o_declarar_que_no_tiene(client, google):
    t = login_google(client, google, "t", claims("g-501", "nuevo@gmail.com"))["access_token"]
    h = {"Authorization": f"Bearer {t}"}
    base = {"boleta_empleado": "2027000001", "telefono": "5511111111"}
    assert client.put("/auth/me/perfil", json=base, headers=h).status_code == 422
    assert client.put("/auth/me/perfil", json={**base, "correo_institucional": "yo@gmail.com"}, headers=h).status_code == 422
    # Ya es el correo de acceso de otra persona
    assert client.put("/auth/me/perfil", json={**base, "correo_institucional": ALUMNO}, headers=h).status_code == 409
    r = client.put("/auth/me/perfil", json={**base, "sin_correo_institucional": True}, headers=h)
    assert r.status_code == 200 and r.json()["perfil_completo"] is True


def test_cuenta_institucional_no_necesita_declarar_correo(client):
    h = entrar(client, "prueba.alumno2@alumno.ipn.mx")
    r = client.put("/auth/me/perfil", json={"boleta_empleado": "2026000002", "telefono": "5512345678"}, headers=h)
    assert r.json()["perfil_completo"] is True


# ---------------------------------------------------------------------
# Servicios disponibles
# ---------------------------------------------------------------------

@pytest.fixture
def laptop_solo_institucional(client):
    """Fija el valor de la semilla (préstamo solo con cuenta del IPN), sin depender de lo que
    se haya cambiado en la base de desarrollo desde la pantalla de Conocimiento."""
    r = client.patch("/admin/servicios/laptop", json={"permite_cuenta_personal": False}, headers=entrar(client, ADMIN))
    assert r.status_code == 200, r.text


def test_cuenta_personal_solo_pide_servicios_permitidos(client, laptop_solo_institucional):
    h = entrar(client, EXTERNO)
    assert client.post("/tickets", json=CORREO, headers=h).status_code == 201
    r = client.post("/tickets", json=LAPTOP, headers=h)
    assert r.status_code == 422 and "cuentas del IPN" in r.json()["detail"]


def test_autollenado_con_cuenta_personal(client):
    t = client.post("/tickets", json=CORREO, headers=entrar(client, EXTERNO)).json()
    assert t["datos"]["cuenta_afectada"] == "prueba.externo@alumno.ipn.mx"
    assert t["datos"]["correo_alterno"] == EXTERNO
    s = client.get(f"/tickets/{t['folio']}", headers=entrar(client, "prueba.correo@ipn.mx")).json()["solicitante"]
    assert s["cuenta_verificada"] is False and s["correo_ipn"] == "prueba.externo@alumno.ipn.mx"


def test_asistente_con_cuenta_personal(client, ia, laptop_solo_institucional):
    h = entrar(client, EXTERNO)
    conv = conversar(client, h, ia, ("necesito una laptop", interp(servicio="laptop")))
    assert "cuenta personal" in conv["mensajes"][0]["contenido"]
    assert "solo está disponible para cuentas del IPN" in ultimo(conv) and conv["servicio"] is None

    conv = conversar_en(client, h, ia, conv["id"], (
        "no puedo entrar a mi correo, está bloqueado",
        interp(servicio="correo", datos={"tipo_tramite": "bloqueo"}, descripcion="Cuenta bloqueada"),
    ))
    # No pregunta el correo alterno (es su cuenta personal): pasa directo a la credencial
    assert "Credencial IPN o INE" in ultimo(conv)
    conv = subir(client, h, conv["id"], "ine.jpg", JPG).json()
    assert "Cuenta institucional: prueba.externo@alumno.ipn.mx" in ultimo(conv)
    assert f"Correo alterno: {EXTERNO}" in ultimo(conv)


def test_cuenta_institucional_si_pregunta_correo_alterno(client, ia):
    conv = conversar(client, entrar(client, ALUMNO), ia, (
        "mi contraseña expira", interp(servicio="correo", datos={"tipo_tramite": "contrasena"}, descripcion="Contraseña"),
    ))
    assert "¿A qué correo personal" in ultimo(conv)


# ---------------------------------------------------------------------
# Vinculación al entrar con la cuenta institucional declarada
# ---------------------------------------------------------------------

def test_vincular_confirmando(client, google):
    r = login_google(client, google, "inst", claims("g-600", "prueba.externo@alumno.ipn.mx", "Externo"))
    assert r["vincular_con"].startswith("p***") and r["vincular_con"].endswith("@example.com")
    h = {"Authorization": f"Bearer {r['access_token']}"}

    unido = client.post("/auth/vincular", json={"unir": True}, headers=h).json()
    assert unido["usuario"]["correo"] == EXTERNO and unido["usuario"]["cuenta_verificada"] is True
    assert unido["vincular_con"] is None

    # Ya verificada, puede pedir cualquier servicio
    h2 = {"Authorization": f"Bearer {unido['access_token']}"}
    assert client.post("/tickets", json=LAPTOP, headers=h2).status_code == 201

    # Entrar otra vez con la cuenta institucional lleva a la misma persona
    otra_vez = login_google(client, google, "inst", claims("g-600", "prueba.externo@alumno.ipn.mx"))
    assert otra_vez["usuario"]["id"] == unido["usuario"]["id"]


def test_vincular_rechazando_quita_el_reclamo(client, google):
    r = login_google(client, google, "inst", claims("g-601", "prueba.externo@alumno.ipn.mx"))
    h = {"Authorization": f"Bearer {r['access_token']}"}
    sigue = client.post("/auth/vincular", json={"unir": False}, headers=h).json()
    assert sigue["usuario"]["correo"] == "prueba.externo@alumno.ipn.mx" and sigue["vincular_con"] is None
    externo = client.get("/auth/me", headers=entrar(client, EXTERNO)).json()
    assert externo["correo_institucional"] is None and externo["perfil_completo"] is False


def test_sin_vinculacion_pendiente(client):
    assert client.post("/auth/vincular", json={"unir": True}, headers=entrar(client, ALUMNO)).status_code == 422


# ---------------------------------------------------------------------
# Una solicitud abierta por servicio
# ---------------------------------------------------------------------

@pytest.fixture
def con_limite(monkeypatch):
    monkeypatch.setattr(get_settings(), "max_abiertas_por_servicio", 1)


@pytest.fixture
def prestamo_abierto(client, monkeypatch):
    """Asegura que el alumno 1 tenga un préstamo abierto, sin depender del estado de la base de desarrollo."""
    monkeypatch.setattr(get_settings(), "max_abiertas_por_servicio", 0)
    client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO))
    monkeypatch.setattr(get_settings(), "max_abiertas_por_servicio", 1)


def test_limite_de_solicitudes_abiertas(client, prestamo_abierto):
    r = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO))
    assert r.status_code == 422 and "Ya tienes una solicitud abierta de Préstamo de laptops (TKT-" in r.json()["detail"]


def test_limite_en_el_asistente(client, ia, prestamo_abierto):
    conv = conversar(client, entrar(client, ALUMNO), ia, ("necesito una laptop", interp(servicio="laptop")))
    assert "Ya tienes una solicitud abierta de Préstamo de laptops con el folio TKT-" in ultimo(conv)
    assert conv["servicio"] is None


def test_al_cerrar_se_puede_volver_a_pedir(client, prestamo_abierto):
    h, alumno = entrar(client, PRESTAMOS), entrar(client, ALUMNO)
    # Se cierran todos los préstamos abiertos del alumno, incluidos los de la base de desarrollo
    for t in client.get("/tickets/mios", headers=alumno).json():
        if t["servicio"]["clave"] == "laptop" and t["estado"] not in ("concluida", "cancelada"):
            client.post(f"/tickets/{t['folio']}/estado", json={"estado": "cancelada", "nota": "Prueba"}, headers=h)
    assert client.post("/tickets", json=LAPTOP, headers=alumno).status_code == 201

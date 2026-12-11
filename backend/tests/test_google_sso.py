"""Inicio de sesión con Google con la verificación del token simulada."""

import pytest

from app.config import get_settings
from app.services import google_sso


@pytest.fixture
def google(monkeypatch):
    monkeypatch.setattr(get_settings(), "google_client_id", "cliente-de-prueba.apps.googleusercontent.com")
    tokens: dict[str, dict] = {}

    def verificar(credencial):
        if credencial not in tokens:
            raise google_sso.TokenInvalido("firma inválida")
        return tokens[credencial]

    monkeypatch.setattr(google_sso, "verificar_token", verificar)
    return tokens


def claims(sub, correo, nombre="Persona", verificado=True):
    return {"sub": sub, "email": correo, "name": nombre, "email_verified": verificado}


def test_alumno_nuevo_se_registra_como_solicitante(client, google):
    google["t1"] = claims("g-100", "nuevo.alumno@alumno.ipn.mx", "Nuevo Alumno")
    r = client.post("/auth/google", json={"credencial": "t1"})
    assert r.status_code == 200, r.text
    u = r.json()["usuario"]
    assert u["rol"] == "solicitante" and u["perfil_completo"] is False

    # El segundo ingreso reconoce a la misma persona
    assert client.post("/auth/google", json={"credencial": "t1"}).json()["usuario"]["id"] == u["id"]


def test_personal_preregistrado_se_vincula(client, google):
    h = {"Authorization": "Bearer " + client.post("/auth/dev-login", json={"correo": "prueba.admin@ipn.mx"}).json()["access_token"]}
    client.post("/admin/usuarios", headers=h, json={
        "correo": "tecnico.nuevo@ipn.mx", "nombre": "Técnico", "rol": "personal", "areas": ["redes"],
    })
    google["t2"] = claims("g-200", "Tecnico.Nuevo@ipn.mx", "Técnico Nuevo Apellido")
    u = client.post("/auth/google", json={"credencial": "t2"}).json()["usuario"]
    assert u["rol"] == "personal" and u["nombre"] == "Técnico Nuevo Apellido"
    assert [a["clave"] for a in u["areas"]] == ["redes"]


def test_correo_sin_verificar_se_rechaza(client, google):
    google["t"] = claims("g-301", "x@alumno.ipn.mx", verificado=False)
    assert client.post("/auth/google", json={"credencial": "t"}).status_code == 403


def test_token_invalido(client, google):
    assert client.post("/auth/google", json={"credencial": "falsificado"}).status_code == 401


def test_cuenta_desactivada(client, google):
    h = {"Authorization": "Bearer " + client.post("/auth/dev-login", json={"correo": "prueba.admin@ipn.mx"}).json()["access_token"]}
    alumno = client.get("/admin/usuarios", params={"q": "prueba.alumno2"}, headers=h).json()[0]
    client.patch(f"/admin/usuarios/{alumno['id']}", json={"activo": False}, headers=h)
    google["t"] = claims("g-400", "prueba.alumno2@alumno.ipn.mx")
    assert client.post("/auth/google", json={"credencial": "t"}).status_code == 403


def test_sin_configurar(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "google_client_id", "")
    assert client.post("/auth/google", json={"credencial": "x"}).status_code == 503

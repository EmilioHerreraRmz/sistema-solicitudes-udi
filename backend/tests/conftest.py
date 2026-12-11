"""Las pruebas corren contra la base de datos de Docker dentro de una transacción
que se revierte al final, así que no dejan datos en la base de desarrollo.

Requieren el contenedor ttr-db encendido con los datos de db/03_datos_prueba.sql.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import engine, get_db
from app.main import app
from app.services import notificaciones


@pytest.fixture(autouse=True)
def sin_limite_de_solicitudes(monkeypatch):
    """Las pruebas crean varias solicitudes del mismo alumno; el límite se prueba aparte."""
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "max_abiertas_por_servicio", 0)


@pytest.fixture(autouse=True)
def correos(monkeypatch):
    """Captura los correos en una lista en lugar de enviarlos por SMTP."""
    enviados: list[notificaciones.Correo] = []
    monkeypatch.setattr(notificaciones, "enviar", enviados.append)
    return enviados


@pytest.fixture
def client():
    conexion = engine.connect()
    transaccion = conexion.begin()
    sesion = Session(
        bind=conexion,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    app.dependency_overrides[get_db] = lambda: sesion
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        sesion.close()
        transaccion.rollback()
        conexion.close()


def entrar(client: TestClient, correo: str) -> dict[str, str]:
    """Inicia sesión simulada y devuelve el encabezado de autorización."""
    r = client.post("/auth/dev-login", json={"correo": correo})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


ALUMNO = "prueba.alumno1@alumno.ipn.mx"
ALUMNO_SIN_PERFIL = "prueba.alumno2@alumno.ipn.mx"
EXTERNO = "prueba.externo@example.com"  # cuenta personal, declaró prueba.externo@alumno.ipn.mx
ADMIN = "prueba.admin@ipn.mx"
PRESTAMOS = "prueba.prestamos@ipn.mx"
REDES = "prueba.redes@ipn.mx"
MANTENIMIENTO = "prueba.mantenimiento@ipn.mx"

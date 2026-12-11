from tests.conftest import ALUMNO, PRESTAMOS, REDES, entrar
from tests.test_api import LAPTOP, soporte


def test_correo_al_registrar_y_en_cada_cambio_de_estado(client, correos):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    assert len(correos) == 1
    assert correos[0].para == "prueba.alumno1@alumno.ipn.mx"
    assert correos[0].asunto == f"Solicitud registrada: {folio}"
    assert "Préstamos" in correos[0].cuerpo

    h = entrar(client, PRESTAMOS)
    client.post(f"/tickets/{folio}/tomar", headers=h)
    client.post(f"/tickets/{folio}/estado", json={"estado": "en_proceso"}, headers=h)
    client.post(f"/tickets/{folio}/estado", json={"estado": "concluida", "nota": "Pasa por tu laptop a la ventanilla"}, headers=h)

    assert [c.asunto for c in correos[1:]] == [f"{folio}: En revisión", f"{folio}: En proceso", f"{folio}: Concluida"]
    assert "Comentario de la UDI: Pasa por tu laptop a la ventanilla" in correos[-1].cuerpo


def test_sin_correo_si_la_operacion_falla_o_no_cambia_el_estado(client, correos):
    folio = client.post("/tickets", json=soporte("red"), headers=entrar(client, ALUMNO)).json()["folio"]
    h = entrar(client, REDES)
    client.post(f"/tickets/{folio}/estado", json={"estado": "concluida"}, headers=h)  # transición inválida
    client.post(f"/tickets/{folio}/area", json={"area": "mantenimiento"}, headers=h)  # reasignar no cambia el estado
    assert len(correos) == 1  # solo el de registro


def test_se_pueden_desactivar(client, correos, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "notificaciones", False)
    client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO))
    assert correos == []

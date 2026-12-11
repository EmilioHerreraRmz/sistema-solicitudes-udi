from tests.conftest import ADMIN, ALUMNO, PRESTAMOS, entrar
from tests.test_api import LAPTOP, soporte
from tests.test_asistente import conversar, ia, interp  # noqa: F401 (fixture ia)


def metricas(client, correo=ADMIN, **params):
    r = client.get("/metricas", params=params, headers=entrar(client, correo))
    assert r.status_code == 200, r.text
    return r.json()


def test_conteos_por_estado_servicio_y_dia(client):
    antes = metricas(client)
    h = entrar(client, ALUMNO)
    folio = client.post("/tickets", json=LAPTOP, headers=h).json()["folio"]
    client.post("/tickets", json=soporte("red"), headers=h)

    hp = entrar(client, PRESTAMOS)
    client.post(f"/tickets/{folio}/tomar", headers=hp)
    client.post(f"/tickets/{folio}/estado", json={"estado": "en_proceso"}, headers=hp)
    client.post(f"/tickets/{folio}/estado", json={"estado": "concluida"}, headers=hp)

    m = metricas(client)
    assert m["total"] == antes["total"] + 2
    assert m["por_estado"]["concluida"] == antes["por_estado"]["concluida"] + 1
    assert m["por_estado"]["recibida"] == antes["por_estado"]["recibida"] + 1
    assert m["concluidos_hoy"] == antes["concluidos_hoy"] + 1
    assert m["horas_resolucion"]["promedio"] is not None
    assert len(m["serie_diaria"]) == 30
    assert sum(d["recibidos"] for d in m["serie_diaria"]) == m["total"]
    servicios = {s["nombre"]: s["tickets"] for s in m["por_servicio"]}
    antes_serv = {s["nombre"]: s["tickets"] for s in antes["por_servicio"]}
    assert servicios["Préstamo de laptops"] == antes_serv.get("Préstamo de laptops", 0) + 1


def test_personal_solo_ve_sus_areas_y_no_las_del_asistente(client):
    h = entrar(client, ALUMNO)
    client.post("/tickets", json=soporte("red"), headers=h)
    m = metricas(client, PRESTAMOS)
    assert {a["nombre"] for a in m["por_area"]} <= {"Préstamos"}
    assert m["asistente"] is None


def test_indicadores_del_asistente(client, ia):
    antes = metricas(client)["asistente"]
    h = entrar(client, ALUMNO)
    conversar(client, h, ia, ("¿dónde saco copias?", interp(tipo="fuera_alcance", confianza=0.8)))
    conversar(client, h, ia, ("ya no", interp(tipo="cancelar")))
    a = metricas(client)["asistente"]
    assert a["conversaciones"] == antes["conversaciones"] + 2
    assert a["abandonadas"] == antes["abandonadas"] + 1
    assert a["mensajes_fuera_alcance"] == antes["mensajes_fuera_alcance"] + 1


def test_permisos_y_rango(client):
    assert client.get("/metricas", headers=entrar(client, ALUMNO)).status_code == 403
    h = entrar(client, ADMIN)
    assert client.get("/metricas", params={"desde": "2026-10-10", "hasta": "2026-10-01"}, headers=h).status_code == 422
    assert client.get("/metricas", params={"desde": "2024-01-01", "hasta": "2026-01-01"}, headers=h).status_code == 422
    m = metricas(client, desde="2026-10-01", hasta="2026-10-07")
    assert len(m["serie_diaria"]) == 7

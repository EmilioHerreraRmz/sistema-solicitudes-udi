from tests.conftest import (
    ADMIN,
    ALUMNO,
    ALUMNO_SIN_PERFIL,
    MANTENIMIENTO,
    PRESTAMOS,
    REDES,
    entrar,
)

LAPTOP = {
    "servicio": "laptop",
    "descripcion": "Necesito una laptop para la práctica de la clase.",
    "datos": {
        "asignatura": "Bases de datos",
        "docente": "Docente de prueba",
        "fecha": "2026-10-21",
        "hora_inicio": "15:00",
        "hora_fin": "17:00",
    },
}


def soporte(tipo_falla: str) -> dict:
    return {
        "servicio": "soporte",
        "descripcion": "El equipo no funciona desde la mañana.",
        "datos": {"tipo_falla": tipo_falla, "ubicacion": "Laboratorio 3", "equipo": "PC 07"},
    }


# ---------------------------------------------------------------------
# Autenticación y perfil
# ---------------------------------------------------------------------

def test_salud(client):
    assert client.get("/salud").json() == {"estado": "ok"}


def test_login_correo_inexistente(client):
    r = client.post("/auth/dev-login", json={"correo": "nadie@ipn.mx"})
    assert r.status_code == 401


def test_endpoints_requieren_sesion(client):
    assert client.get("/tickets/mios").status_code == 401


def test_perfil_incompleto_bloquea_solicitud_hasta_completarlo(client):
    h = entrar(client, ALUMNO_SIN_PERFIL)
    assert client.get("/auth/me", headers=h).json()["perfil_completo"] is False

    r = client.post("/tickets", json=LAPTOP, headers=h)
    assert r.status_code == 422
    assert "perfil" in r.json()["detail"]

    r = client.put("/auth/me/perfil", json={"boleta_empleado": "2026000002", "telefono": "5512345678"}, headers=h)
    assert r.status_code == 200 and r.json()["perfil_completo"] is True
    assert client.post("/tickets", json=LAPTOP, headers=h).status_code == 201


def test_perfil_valida_telefono(client):
    h = entrar(client, ALUMNO_SIN_PERFIL)
    r = client.put("/auth/me/perfil", json={"boleta_empleado": "2026000002", "telefono": "55-1234"}, headers=h)
    assert r.status_code == 422


# ---------------------------------------------------------------------
# Servicios y creación de tickets
# ---------------------------------------------------------------------

def test_servicios_con_campos_y_requisitos(client):
    servicios = client.get("/servicios", headers=entrar(client, ALUMNO)).json()
    por_clave = {s["clave"]: s for s in servicios}
    assert set(por_clave) == {"correo", "laptop", "soporte"}
    assert [c["clave"] for c in por_clave["laptop"]["campos"]][:2] == ["asignatura", "docente"]
    assert por_clave["soporte"]["area"] is None


def test_crear_ticket_genera_folio_area_e_historial(client):
    r = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO))
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["folio"].startswith("TKT-")
    assert t["estado"] == "recibida"
    assert t["area"]["clave"] == "prestamos"
    assert len(t["historial"]) == 1 and t["historial"][0]["estado_nuevo"] == "recibida"


def test_soporte_se_dirige_por_tipo_de_falla(client):
    h = entrar(client, ALUMNO)
    assert client.post("/tickets", json=soporte("red"), headers=h).json()["area"]["clave"] == "redes"
    assert client.post("/tickets", json=soporte("equipo"), headers=h).json()["area"]["clave"] == "mantenimiento"


def test_faltan_datos_obligatorios(client):
    datos = {**LAPTOP, "datos": {"asignatura": "Bases de datos"}}
    r = client.post("/tickets", json=datos, headers=entrar(client, ALUMNO))
    assert r.status_code == 422
    assert "Docente a cargo" in r.json()["detail"]


def test_valida_tipos_de_campo(client):
    h = entrar(client, ALUMNO)
    mala_hora = {**LAPTOP, "datos": {**LAPTOP["datos"], "hora_inicio": "3 pm"}}
    assert client.post("/tickets", json=mala_hora, headers=h).status_code == 422
    assert client.post("/tickets", json=soporte("impresora"), headers=h).status_code == 422
    extra = {**LAPTOP, "datos": {**LAPTOP["datos"], "color": "rojo"}}
    assert client.post("/tickets", json=extra, headers=h).status_code == 422


# ---------------------------------------------------------------------
# Visibilidad por rol y área
# ---------------------------------------------------------------------

def test_visibilidad_por_area(client):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]

    bandeja_prestamos = client.get("/tickets", headers=entrar(client, PRESTAMOS)).json()
    assert folio in [t["folio"] for t in bandeja_prestamos]

    h_redes = entrar(client, REDES)
    assert folio not in [t["folio"] for t in client.get("/tickets", headers=h_redes).json()]
    assert client.get(f"/tickets/{folio}", headers=h_redes).status_code == 404

    assert client.get(f"/tickets/{folio}", headers=entrar(client, ADMIN)).status_code == 200


def test_solicitante_no_ve_tickets_ajenos_ni_la_bandeja(client):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    h_otro = entrar(client, ALUMNO_SIN_PERFIL)
    assert client.get(f"/tickets/{folio}", headers=h_otro).status_code == 404
    assert client.get("/tickets", headers=h_otro).status_code == 403


# ---------------------------------------------------------------------
# Ciclo de vida
# ---------------------------------------------------------------------

def test_ciclo_completo_hasta_concluida(client):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    h = entrar(client, PRESTAMOS)

    t = client.post(f"/tickets/{folio}/tomar", headers=h).json()
    assert t["estado"] == "en_revision" and t["asignado"]["nombre"] == "Personal Préstamos Prueba"

    t = client.post(f"/tickets/{folio}/estado", json={"estado": "en_proceso"}, headers=h).json()
    assert t["estado"] == "en_proceso"

    t = client.post(f"/tickets/{folio}/estado", json={"estado": "concluida", "nota": "Laptop entregada"}, headers=h).json()
    assert t["estado"] == "concluida" and t["cerrado_en"] is not None
    assert [x["estado_nuevo"] for x in t["historial"]] == ["recibida", "en_revision", "en_proceso", "concluida"]

    r = client.post(f"/tickets/{folio}/estado", json={"estado": "en_proceso"}, headers=h)
    assert r.status_code == 422


def test_no_se_salta_estados(client):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    r = client.post(f"/tickets/{folio}/estado", json={"estado": "concluida"}, headers=entrar(client, PRESTAMOS))
    assert r.status_code == 422


def test_cancelar_exige_motivo(client):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    h = entrar(client, PRESTAMOS)
    assert client.post(f"/tickets/{folio}/estado", json={"estado": "cancelada"}, headers=h).status_code == 422
    r = client.post(f"/tickets/{folio}/estado", json={"estado": "cancelada", "nota": "Credencial vencida"}, headers=h)
    assert r.json()["estado"] == "cancelada"


def test_solicitante_no_cambia_estados(client):
    h = entrar(client, ALUMNO)
    folio = client.post("/tickets", json=LAPTOP, headers=h).json()["folio"]
    assert client.post(f"/tickets/{folio}/estado", json={"estado": "en_revision"}, headers=h).status_code == 403


def test_reasignar_area(client):
    folio = client.post("/tickets", json=soporte("red"), headers=entrar(client, ALUMNO)).json()["folio"]
    h_redes = entrar(client, REDES)

    t = client.post(f"/tickets/{folio}/area", json={"area": "mantenimiento", "nota": "Es falla del equipo"}, headers=h_redes).json()
    assert t["area"]["clave"] == "mantenimiento"
    assert "Reasignado de Redes a Mantenimiento" in t["historial"][-1]["nota"]

    assert client.get(f"/tickets/{folio}", headers=h_redes).status_code == 404
    assert client.get(f"/tickets/{folio}", headers=entrar(client, MANTENIMIENTO)).status_code == 200


def test_comentarios_entre_solicitante_y_personal(client):
    h_alumno = entrar(client, ALUMNO)
    folio = client.post("/tickets", json=LAPTOP, headers=h_alumno).json()["folio"]
    client.post(f"/tickets/{folio}/comentarios", json={"texto": "¿Ya está lista?"}, headers=h_alumno)
    client.post(f"/tickets/{folio}/comentarios", json={"texto": "Pasa a la UDI."}, headers=entrar(client, PRESTAMOS))

    comentarios = client.get(f"/tickets/{folio}", headers=h_alumno).json()["comentarios"]
    assert [c["texto"] for c in comentarios] == ["¿Ya está lista?", "Pasa a la UDI."]


def test_mis_tickets_solo_propios(client):
    h = entrar(client, ALUMNO)
    client.post("/tickets", json=LAPTOP, headers=h)
    mios = client.get("/tickets/mios", headers=h).json()
    assert all(t["solicitante"]["nombre"] == "Alumno Uno Prueba" for t in mios)
    assert len(mios) >= 3  # 2 de los datos de prueba + el nuevo


def test_detalle_incluye_contacto_del_solicitante(client):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    s = client.get(f"/tickets/{folio}", headers=entrar(client, PRESTAMOS)).json()["solicitante"]
    assert s["correo"] == ALUMNO and s["telefono"] == "5500000006" and s["boleta_empleado"] == "2026000001"


def test_lista_de_areas(client):
    areas = client.get("/areas", headers=entrar(client, PRESTAMOS)).json()
    assert [a["clave"] for a in areas] == ["correo", "prestamos", "mantenimiento", "redes"]

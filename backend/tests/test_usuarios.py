from tests.conftest import ADMIN, ALUMNO, PRESTAMOS, REDES, entrar

LAPTOP = {
    "servicio": "laptop",
    "descripcion": "Necesito una laptop para la práctica.",
    "datos": {"asignatura": "Redes", "docente": "Martínez", "fecha": "2026-10-21", "hora_inicio": "15:00", "hora_fin": "17:00"},
}


def admin(client):
    return entrar(client, ADMIN)


def usuario_por_correo(client, correo):
    return client.get("/admin/usuarios", params={"q": correo}, headers=admin(client)).json()[0]


# ---------------------------------------------------------------------
# Pre-registro
# ---------------------------------------------------------------------

def test_preregistro_de_auxiliar_con_cuenta_de_alumno(client):
    r = client.post("/admin/usuarios", headers=admin(client), json={
        "correo": "Auxiliar.Nuevo@alumno.ipn.mx", "nombre": "Auxiliar Nuevo", "rol": "personal", "areas": ["prestamos"],
    })
    assert r.status_code == 201, r.text
    u = r.json()
    assert u["correo"] == "auxiliar.nuevo@alumno.ipn.mx" and u["registrado"] is False
    assert [a["clave"] for a in u["areas"]] == ["prestamos"]

    # Entra con su rol y ve la bandeja de su área
    h = entrar(client, "auxiliar.nuevo@alumno.ipn.mx")
    assert client.get("/tickets", headers=h).status_code == 200


def test_reglas_del_preregistro(client):
    h = admin(client)
    base = {"correo": "nuevo@ipn.mx", "nombre": "Persona Nueva", "rol": "personal", "areas": ["redes"]}
    assert client.post("/admin/usuarios", json={**base, "correo": "nuevo@gmail.com"}, headers=h).status_code == 422
    assert client.post("/admin/usuarios", json={**base, "areas": []}, headers=h).status_code == 422
    assert client.post("/admin/usuarios", json={**base, "areas": ["cafeteria"]}, headers=h).status_code == 422
    assert client.post("/admin/usuarios", json={**base, "rol": "solicitante"}, headers=h).status_code == 422
    assert client.post("/admin/usuarios", json={**base, "correo": "aux@alumno.ipn.mx", "rol": "administrador"}, headers=h).status_code == 422
    assert client.post("/admin/usuarios", json={**base, "correo": "prueba.redes@ipn.mx"}, headers=h).status_code == 422


def test_solo_administrador_gestiona_usuarios(client):
    assert client.get("/admin/usuarios", headers=entrar(client, PRESTAMOS)).status_code == 403


# ---------------------------------------------------------------------
# Edición de roles y áreas
# ---------------------------------------------------------------------

def test_promover_solicitante_a_personal(client):
    alumno = usuario_por_correo(client, "prueba.alumno2")
    r = client.patch(f"/admin/usuarios/{alumno['id']}", json={"rol": "personal", "areas": ["redes"]}, headers=admin(client))
    assert r.status_code == 200 and r.json()["rol"] == "personal"


def test_personal_en_varias_areas_ve_ambas_bandejas(client):
    redes = usuario_por_correo(client, "prueba.redes")
    client.patch(f"/admin/usuarios/{redes['id']}", json={"areas": ["redes", "prestamos"]}, headers=admin(client))
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    assert folio in [t["folio"] for t in client.get("/tickets", headers=entrar(client, REDES)).json()]


def test_quitar_area_libera_sus_tickets_abiertos(client):
    folio = client.post("/tickets", json=LAPTOP, headers=entrar(client, ALUMNO)).json()["folio"]
    client.post(f"/tickets/{folio}/tomar", headers=entrar(client, PRESTAMOS))

    prestamos = usuario_por_correo(client, "prueba.prestamos")
    r = client.patch(f"/admin/usuarios/{prestamos['id']}", json={"areas": ["redes"]}, headers=admin(client))
    assert r.status_code == 200

    ticket = client.get(f"/tickets/{folio}", headers=admin(client)).json()
    assert ticket["asignado"] is None
    assert "Ticket liberado" in ticket["historial"][-1]["nota"]
    assert ticket["estado"] == "en_revision"  # el estado no cambia


def test_desactivar_usuario_cierra_su_acceso(client):
    h = entrar(client, PRESTAMOS)
    prestamos = usuario_por_correo(client, "prueba.prestamos")
    client.patch(f"/admin/usuarios/{prestamos['id']}", json={"activo": False}, headers=admin(client))
    assert client.get("/auth/me", headers=h).status_code == 401
    assert client.post("/auth/dev-login", json={"correo": "prueba.prestamos@ipn.mx"}).status_code == 401


def test_personal_requiere_area(client):
    alumno = usuario_por_correo(client, "prueba.alumno2")
    r = client.patch(f"/admin/usuarios/{alumno['id']}", json={"rol": "personal"}, headers=admin(client))
    assert r.status_code == 422


def test_cambiar_a_solicitante_quita_areas(client):
    redes = usuario_por_correo(client, "prueba.redes")
    r = client.patch(f"/admin/usuarios/{redes['id']}", json={"rol": "solicitante"}, headers=admin(client))
    assert r.json()["areas"] == []


# ---------------------------------------------------------------------
# Protección de administradores
# ---------------------------------------------------------------------

def test_el_administrador_no_se_quita_su_rol(client):
    yo = usuario_por_correo(client, "prueba.admin")
    h = admin(client)
    assert client.patch(f"/admin/usuarios/{yo['id']}", json={"rol": "personal", "areas": ["redes"]}, headers=h).status_code == 422
    assert client.patch(f"/admin/usuarios/{yo['id']}", json={"activo": False}, headers=h).status_code == 422


def test_siempre_queda_un_administrador(client):
    h = admin(client)
    otro = client.post("/admin/usuarios", headers=h, json={"correo": "jefe2@ipn.mx", "nombre": "Jefe Dos", "rol": "administrador"}).json()
    # Con dos administradores, uno puede degradar al otro
    assert client.patch(f"/admin/usuarios/{otro['id']}", json={"rol": "solicitante"}, headers=h).status_code == 200


def test_busqueda_y_filtros(client):
    h = admin(client)
    assert {u["correo"] for u in client.get("/admin/usuarios", params={"rol": "personal"}, headers=h).json()} >= {
        "prueba.redes@ipn.mx", "prueba.prestamos@ipn.mx"
    }
    por_area = client.get("/admin/usuarios", params={"area": "redes"}, headers=h).json()
    assert [u["correo"] for u in por_area] == ["prueba.redes@ipn.mx"]


# ---------------------------------------------------------------------
# Aviso de privacidad (RNF-02)
# ---------------------------------------------------------------------

def test_aviso_de_privacidad_al_primer_ingreso(client, monkeypatch):
    from app.config import get_settings
    # Versión que nadie ha leído, para no depender de la base de desarrollo
    monkeypatch.setattr(get_settings(), "aviso_privacidad_version", "prueba-nueva")
    h = entrar(client, ALUMNO)
    assert client.get("/auth/me", headers=h).json()["aviso_pendiente"] is True
    r = client.post("/auth/me/aviso-privacidad", headers=h)
    assert r.status_code == 200 and r.json()["aviso_pendiente"] is False
    assert client.get("/auth/me", headers=h).json()["aviso_pendiente"] is False


def test_nueva_version_del_aviso_se_vuelve_a_mostrar(client, monkeypatch):
    from app.config import get_settings
    h = entrar(client, ALUMNO)
    client.post("/auth/me/aviso-privacidad", headers=h)
    monkeypatch.setattr(get_settings(), "aviso_privacidad_version", "2027-01")
    assert client.get("/auth/me", headers=h).json()["aviso_pendiente"] is True

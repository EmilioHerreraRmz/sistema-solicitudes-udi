from tests.conftest import ADMIN, ALUMNO, PRESTAMOS, entrar
from tests.test_asistente import conversar, conversar_en, ia, interp, ultimo  # noqa: F401 (fixture ia)

IMPRESION = {
    "clave": "impresion",
    "nombre": "Impresiones",
    "descripcion": "Impresión de documentos académicos en la UDI.",
    "area": "mantenimiento",
}


def admin(client):
    return entrar(client, ADMIN)


def campos_de(client, clave):
    servicios = client.get("/admin/servicios", headers=admin(client)).json()
    return {c["clave"]: c for c in next(s for s in servicios if s["clave"] == clave)["campos"]}


# ---------------------------------------------------------------------
# Permisos
# ---------------------------------------------------------------------

def test_solo_administrador(client):
    assert client.get("/admin/servicios", headers=entrar(client, PRESTAMOS)).status_code == 403
    assert client.get("/admin/servicios", headers=entrar(client, ALUMNO)).status_code == 403
    assert client.get("/admin/servicios", headers=admin(client)).status_code == 200


# ---------------------------------------------------------------------
# Servicios
# ---------------------------------------------------------------------

def test_servicio_nuevo_queda_disponible_para_el_asistente(client, ia):
    """RNF-09: un cuarto servicio se agrega solo con datos y el asistente lo usa."""
    h = admin(client)
    assert client.post("/admin/servicios", json=IMPRESION, headers=h).status_code == 201
    client.post("/admin/servicios/impresion/campos", headers=h, json={
        "clave": "paginas", "etiqueta": "Número de páginas", "tipo": "numero",
        "pregunta": "¿Cuántas páginas necesitas imprimir?",
    })
    client.post("/admin/servicios/impresion/requisitos", headers=h, json={
        "nombre": "Archivo a imprimir", "formatos": ["pdf"], "obligatorio": False,
    })

    h_alumno = entrar(client, ALUMNO)
    nombres = [s["clave"] for s in client.get("/servicios", headers=h_alumno).json()]
    assert "impresion" in nombres

    conv = conversar(client, h_alumno, ia, (
        "quiero imprimir mi tesis", interp(servicio="impresion", descripcion="Impresión de tesis"),
    ))
    assert "impresiones" in conv["mensajes"][0]["contenido"]  # el saludo ya lo menciona
    assert "¿Cuántas páginas" in ultimo(conv)
    conv = conversar_en(client, h_alumno, ia, conv["id"], ("son 120", interp(servicio="impresion", datos={"paginas": "120"})))
    assert "Archivo a imprimir (opcional)" in ultimo(conv)
    conv = conversar_en(client, h_alumno, ia, conv["id"], ("sí", interp(tipo="confirmar", servicio="impresion")))
    ticket = client.get(f"/tickets/{conv['ticket_folio']}", headers=h_alumno).json()
    assert ticket["area"]["clave"] == "mantenimiento" and ticket["datos"] == {"paginas": 120}


def test_clave_de_servicio_valida_y_unica(client):
    h = admin(client)
    assert client.post("/admin/servicios", json={**IMPRESION, "clave": "Impresión"}, headers=h).status_code == 422
    assert client.post("/admin/servicios", json={**IMPRESION, "clave": "laptop"}, headers=h).status_code == 422
    assert client.post("/admin/servicios", json={**IMPRESION, "area": "cafeteria"}, headers=h).status_code == 422


def test_servicio_sin_area_necesita_campo_que_enrute(client):
    h = admin(client)
    r = client.post("/admin/servicios", json={**IMPRESION, "area": None}, headers=h)
    assert r.status_code == 201 and r.json()["activo"] is False

    assert client.patch("/admin/servicios/impresion", json={"activo": True}, headers=h).status_code == 422

    client.post("/admin/servicios/impresion/campos", headers=h, json={
        "clave": "tipo", "etiqueta": "Tipo", "tipo": "opcion", "pregunta": "¿Blanco y negro o color?",
        "opciones": [{"valor": "bn", "etiqueta": "Blanco y negro", "area": "mantenimiento"},
                     {"valor": "color", "etiqueta": "Color", "area": "redes"}],
    })
    r = client.patch("/admin/servicios/impresion", json={"activo": True}, headers=h)
    assert r.status_code == 200 and r.json()["activo"] is True


def test_quitar_area_fija_sin_campo_que_enrute_se_rechaza(client):
    h = admin(client)
    assert client.patch("/admin/servicios/laptop", json={"area": None}, headers=h).status_code == 422
    servicios = {s["clave"]: s for s in client.get("/admin/servicios", headers=h).json()}
    assert servicios["laptop"]["area"]["clave"] == "prestamos"


def test_desactivar_servicio(client):
    h = admin(client)
    r = client.patch("/admin/servicios/laptop", json={"activo": False}, headers=h)
    assert r.status_code == 200
    h_alumno = entrar(client, ALUMNO)
    assert "laptop" not in [s["clave"] for s in client.get("/servicios", headers=h_alumno).json()]
    r = client.post("/tickets", headers=h_alumno, json={"servicio": "laptop", "descripcion": "Necesito una laptop", "datos": {}})
    assert r.status_code == 422
    # Sigue visible para el administrador
    assert "laptop" in [s["clave"] for s in client.get("/admin/servicios", headers=h).json()]


# ---------------------------------------------------------------------
# Campos
# ---------------------------------------------------------------------

def test_validaciones_de_campo(client):
    h = admin(client)
    base = {"clave": "salon", "etiqueta": "Salón", "tipo": "texto", "pregunta": "¿En qué salón?"}
    url = "/admin/servicios/laptop/campos"
    assert client.post(url, json={**base, "tipo": "booleano"}, headers=h).status_code == 422
    assert client.post(url, json={**base, "clave": "asignatura"}, headers=h).status_code == 422
    assert client.post(url, json={**base, "tipo": "opcion"}, headers=h).status_code == 422
    malas = [{"valor": "a", "etiqueta": "A", "area": "cafeteria"}]
    assert client.post(url, json={**base, "tipo": "opcion", "opciones": malas}, headers=h).status_code == 422
    r = client.post(url, json=base, headers=h)
    assert r.status_code == 201 and r.json()["orden"] == 6  # va después de los 5 campos de laptop


def test_editar_pregunta_cambia_lo_que_dice_el_asistente(client, ia):
    campo = campos_de(client, "laptop")["asignatura"]
    r = client.patch(f"/admin/campos/{campo['id']}", json={"pregunta": "¿Qué materia cursas?"}, headers=admin(client))
    assert r.status_code == 200
    conv = conversar(client, entrar(client, ALUMNO), ia, ("necesito una laptop", interp(servicio="laptop")))
    assert "¿Qué materia cursas?" in ultimo(conv)


def test_no_se_puede_eliminar_el_campo_que_enruta_soporte(client):
    campo = campos_de(client, "soporte")["tipo_falla"]
    assert client.delete(f"/admin/campos/{campo['id']}", headers=admin(client)).status_code == 422
    assert "tipo_falla" in campos_de(client, "soporte")


def test_eliminar_campo_durante_una_conversacion(client, ia):
    h_alumno = entrar(client, ALUMNO)
    conv = conversar(client, h_alumno, ia, (
        "laptop para redes con Martínez",
        interp(servicio="laptop", datos={"asignatura": "Redes", "docente": "Martínez"}, descripcion="Préstamo de laptop"),
    ))
    campo = campos_de(client, "laptop")["docente"]
    assert client.delete(f"/admin/campos/{campo['id']}", headers=admin(client)).status_code == 204

    conv = conversar_en(client, h_alumno, ia, conv["id"], (
        "mañana de 3 a 5", interp(servicio="laptop", datos={"fecha": "2026-10-20", "hora_inicio": "15:00", "hora_fin": "17:00"}),
    ))
    assert "Credencial IPN vigente" in ultimo(conv)  # ya no pide ni guarda el docente


# ---------------------------------------------------------------------
# Requisitos y artículos
# ---------------------------------------------------------------------

def test_validaciones_de_requisito(client):
    h = admin(client)
    url = "/admin/servicios/correo/requisitos"
    assert client.post(url, json={"nombre": "Comprobante", "formatos": ["docx"]}, headers=h).status_code == 422
    assert client.post(url, json={"nombre": "Comprobante", "formatos": ["pdf"], "tamano_max_mb": 50}, headers=h).status_code == 422
    r = client.post(url, json={"nombre": "Comprobante", "formatos": ["pdf", "pdf"]}, headers=h)
    assert r.status_code == 201 and r.json()["formatos"] == ["pdf"]


def test_articulos_activos_alimentan_al_asistente(client, ia):
    h = admin(client)
    r = client.post("/admin/articulos", headers=h, json={
        "servicio": "laptop", "titulo": "Horario de préstamos", "contenido": "Las laptops se entregan en la ventanilla de la UDI.",
    })
    assert r.status_code == 201 and r.json()["servicio"]["clave"] == "laptop"
    articulo_id = r.json()["id"]

    vistos = []
    ia.responder = lambda pregunta, articulos, historial: vistos.append([a.titulo for a in articulos]) or "ok"
    h_alumno = entrar(client, ALUMNO)
    conversar(client, h_alumno, ia, ("¿dónde recojo la laptop?", interp(tipo="pregunta")))
    assert "Horario de préstamos" in vistos[-1]

    client.patch(f"/admin/articulos/{articulo_id}", json={"activo": False}, headers=h)
    conversar(client, h_alumno, ia, ("¿dónde recojo la laptop?", interp(tipo="pregunta")))
    assert "Horario de préstamos" not in vistos[-1]

    assert client.delete(f"/admin/articulos/{articulo_id}", headers=h).status_code == 204
    assert articulo_id not in [a["id"] for a in client.get("/admin/articulos", headers=h).json()]

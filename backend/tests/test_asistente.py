"""Pruebas del asistente con un intérprete simulado: verifican las decisiones
del backend sin llamar a Gemini (rápidas, gratuitas y repetibles)."""

import pytest

from app.config import get_settings
from app.ia.interprete import IAError, Interpretacion, ParDato
from app.main import app
from app.ia.clasificador import Prediccion, get_clasificador
from app.ia.extractor import get_extractor
from app.routers.conversaciones import get_ia
from tests.conftest import ALUMNO, ALUMNO_SIN_PERFIL, MANTENIMIENTO, PRESTAMOS, REDES, entrar

JPG = b"\xff\xd8\xff\xe0" + b"0" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200
PDF = b"%PDF-1.4\n" + b"0" * 200


def interp(tipo="solicitud", servicio=None, datos=None, descripcion=None, confianza=0.9) -> Interpretacion:
    return Interpretacion(
        tipo=tipo,
        servicio=servicio,
        confianza=confianza,
        datos=[ParDato(clave=k, valor=v) for k, v in (datos or {}).items()],
        descripcion=descripcion,
    )


class IAFalsa:
    """Devuelve interpretaciones en el orden en que se preparan."""

    def __init__(self):
        self.cola: list[Interpretacion] = []
        self.preguntas: list[str] = []
        self.falla = False

    def interpretar(self, catalogo, borrador, historial, texto):
        if self.falla:
            raise IAError("simulada")
        return self.cola.pop(0)

    def responder(self, pregunta, articulos, historial):
        self.preguntas.append(pregunta)
        assert articulos, "debe recibir la base de conocimiento"
        return "Respuesta desde la base de conocimiento."


@pytest.fixture
def ia(client, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "almacen_dir", str(tmp_path))
    falsa = IAFalsa()
    app.dependency_overrides[get_ia] = lambda: falsa
    app.dependency_overrides[get_clasificador] = lambda: None  # solo Gemini, salvo que la prueba lo cambie
    app.dependency_overrides[get_extractor] = lambda: None
    return falsa


def con_clasificador(etiqueta: str, confianza: float, etiquetas=("correo", "laptop", "soporte", "fuera_alcance")) -> list[str]:
    """Activa un clasificador simulado; devuelve la lista de textos que recibió."""
    recibidos: list[str] = []

    class Falso:
        def __init__(self):
            self.etiquetas = list(etiquetas)

        def predecir(self, texto):
            recibidos.append(texto)
            return Prediccion(etiqueta, confianza)

    app.dependency_overrides[get_clasificador] = lambda: Falso()
    return recibidos


def conversar(client, h, ia, *pasos):
    """Abre una conversación y envía cada (texto, interpretación). Devuelve el último estado."""
    conv = client.post("/conversaciones", headers=h).json()
    for texto, i in pasos:
        ia.cola.append(i)
        r = client.post(f"/conversaciones/{conv['id']}/mensajes", json={"texto": texto}, headers=h)
        assert r.status_code == 200, r.text
        conv = r.json()
    return conv


def ultimo(conv) -> str:
    return conv["mensajes"][-1]["contenido"]


def subir(client, h, conv_id, nombre, contenido):
    return client.post(f"/conversaciones/{conv_id}/evidencias", files={"archivo": (nombre, contenido)}, headers=h)


# ---------------------------------------------------------------------

def test_saludo_y_perfil_requerido(client, ia):
    conv = client.post("/conversaciones", headers=entrar(client, ALUMNO)).json()
    assert "préstamo de laptops" in conv["mensajes"][0]["contenido"]
    assert client.post("/conversaciones", headers=entrar(client, ALUMNO_SIN_PERFIL)).status_code == 422


def test_flujo_completo_prestamo_de_laptop(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, (
        "Necesito una compu para mi clase de redes con el profe Martínez",
        interp(servicio="laptop", datos={"asignatura": "Redes", "docente": "Martínez"},
               descripcion="Préstamo de laptop para la clase de Redes"),
    ))
    assert conv["servicio"]["clave"] == "laptop"
    assert "Préstamo de laptops" in ultimo(conv) and "¿Qué día" in ultimo(conv)

    conv = conversar_en(client, h, ia, conv["id"], (
        "mañana de 3 a 5", interp(servicio="laptop", datos={"fecha": "2026-10-19", "hora_inicio": "15:00", "hora_fin": "17:00"}),
    ))
    assert "Credencial IPN vigente" in ultimo(conv)

    r = subir(client, h, conv["id"], "credencial.jpg", JPG)
    assert r.status_code == 201, r.text
    conv = r.json()
    assert "Revisa tu solicitud" in ultimo(conv) and "Préstamos" in ultimo(conv)
    assert conv["esperando_confirmacion"] is True

    conv = conversar_en(client, h, ia, conv["id"], ("sí", interp(tipo="confirmar", servicio="laptop")))
    assert conv["estado"] == "ticket_generado"
    folio = conv["ticket_folio"]
    assert folio in ultimo(conv)

    ticket = client.get(f"/tickets/{folio}", headers=h).json()
    assert ticket["area"]["clave"] == "prestamos"
    assert ticket["datos"]["hora_inicio"] == "15:00"
    assert [e["nombre_archivo"] for e in ticket["evidencias"]] == ["credencial.jpg"]

    # La conversación terminó
    ia.cola.append(interp())
    assert client.post(f"/conversaciones/{conv['id']}/mensajes", json={"texto": "hola"}, headers=h).status_code == 409


def conversar_en(client, h, ia, conv_id, *pasos):
    conv = None
    for texto, i in pasos:
        ia.cola.append(i)
        r = client.post(f"/conversaciones/{conv_id}/mensajes", json={"texto": texto}, headers=h)
        assert r.status_code == 200, r.text
        conv = r.json()
    return conv


def test_soporte_sin_documento_obligatorio_va_a_redes(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, (
        "No hay internet en el laboratorio 3, en la PC 12",
        interp(servicio="soporte", datos={"tipo_falla": "red", "ubicacion": "Laboratorio 3", "equipo": "PC 12"},
               descripcion="Sin conexión a internet en el laboratorio 3"),
    ))
    assert "Área que la atenderá: Redes" in ultimo(conv)
    assert "Captura de pantalla del error" in ultimo(conv)  # se ofrece como opcional
    conv = conversar_en(client, h, ia, conv["id"], ("sí", interp(tipo="confirmar", servicio="soporte")))
    assert conv["ticket_folio"]


def test_dato_invalido_no_se_guarda_y_se_vuelve_a_pedir(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, (
        "laptop para bases de datos con la profa López el 2026-10-20 de 3pm a 5",
        interp(servicio="laptop", datos={"asignatura": "Bases de datos", "docente": "López",
                                         "fecha": "2026-10-20", "hora_inicio": "3pm", "hora_fin": "17:00"},
               descripcion="Préstamo de laptop"),
    ))
    assert "No pude registrar un dato: Hora de inicio" in ultimo(conv)
    assert "¿A qué hora empieza la clase?" in ultimo(conv)


def test_descarta_valores_genericos(client, ia):
    """Gemini a veces devuelve 'clase' como asignatura; no debe guardarse."""
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, (
        "Necesito una compu para mi clase de las 3",
        interp(servicio="laptop", datos={"asignatura": "clase", "hora_inicio": "15:00"}),
    ))
    assert "¿Para qué asignatura" in ultimo(conv)


def test_descripcion_alterada_por_el_modelo_se_reemplaza(client, ia):
    h = entrar(client, ALUMNO)
    datos = {"tipo_falla": "equipo", "ubicacion": "Laboratorio 3", "equipo": "PC 12"}
    conv = conversar(client, h, ia, (
        "La PC 12 del laboratorio 3 no prende",
        interp(servicio="soporte", datos=datos, descripcion="La PC 12 del lab0rat0rio 3 no pr3nde"),
    ))
    assert "Descripción: La PC 12 del laboratorio 3 no prende" in ultimo(conv)


def test_solo_pide_lo_que_falta(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, (
        "no puedo entrar a mi correo, está bloqueado",
        interp(servicio="correo", datos={"tipo_tramite": "bloqueo"}, descripcion="Cuenta de correo bloqueada"),
    ))
    texto = ultimo(conv)
    assert "correo personal" in texto  # siguiente campo: correo_alterno
    assert "bloqueada" not in texto.lower().split("entendido")[0]  # no repregunta el trámite


def test_pregunta_usa_base_de_conocimiento(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, ("¿qué necesito para pedir una laptop?", interp(tipo="pregunta")))
    assert ultimo(conv).startswith("Respuesta desde la base de conocimiento.")
    assert ia.preguntas == ["¿qué necesito para pedir una laptop?"]


def test_fuera_de_alcance_orienta_sin_servicio(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, ("¿dónde saco copias?", interp(tipo="fuera_alcance")))
    assert conv["servicio"] is None and conv["estado"] == "activa"
    assert "Respuesta desde la base de conocimiento." in ultimo(conv)


def test_corregir_tras_resumen_vuelve_a_mostrarlo(client, ia):
    h = entrar(client, ALUMNO)
    datos = {"tipo_falla": "red", "ubicacion": "Laboratorio 3", "equipo": "PC 12"}
    conv = conversar(client, h, ia, ("sin internet", interp(servicio="soporte", datos=datos, descripcion="Sin internet")))
    assert conv["esperando_confirmacion"]
    conv = conversar_en(client, h, ia, conv["id"], (
        "perdón, es el laboratorio 4", interp(tipo="corregir", servicio="soporte", datos={"ubicacion": "Laboratorio 4"}),
    ))
    assert "Laboratorio 4" in ultimo(conv) and conv["esperando_confirmacion"]


def test_cambiar_de_servicio_reinicia_datos_y_documentos(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, ("laptop para redes", interp(servicio="laptop", datos={"asignatura": "Redes"})))
    subir(client, h, conv["id"], "credencial.jpg", JPG)
    conv = conversar_en(client, h, ia, conv["id"], (
        "mejor es que no entro a mi correo", interp(servicio="correo", descripcion="No puede entrar a su correo"),
    ))
    assert conv["servicio"]["clave"] == "correo" and conv["evidencias"] == []
    assert "cambio tu solicitud a Correo institucional" in ultimo(conv)


def test_cancelar(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, ("ya no la necesito", interp(tipo="cancelar")))
    assert conv["estado"] == "abandonada"


def test_falla_del_modelo_no_guarda_nada(client, ia):
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    ia.falla = True
    r = client.post(f"/conversaciones/{conv['id']}/mensajes", json={"texto": "hola"}, headers=h)
    assert r.status_code == 503
    assert len(client.get(f"/conversaciones/{conv['id']}", headers=h).json()["mensajes"]) == 1


def test_conversacion_ajena_no_es_visible(client, ia):
    conv = client.post("/conversaciones", headers=entrar(client, ALUMNO)).json()
    otro = entrar(client, PRESTAMOS)
    assert client.get(f"/conversaciones/{conv['id']}", headers=otro).status_code == 404


# ---------------------------------------------------------------------
# Evidencias
# ---------------------------------------------------------------------

def test_evidencia_requiere_servicio_identificado(client, ia):
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    assert subir(client, h, conv["id"], "credencial.jpg", JPG).status_code == 422


@pytest.mark.parametrize("nombre,contenido,mensaje", [
    ("credencial.png", PNG, "formato no permitido"),        # laptop acepta PDF o JPG
    ("credencial.jpg", PDF, "no es un JPG válido"),          # extensión cambiada
    ("credencial.pdf", b"%PDF" + b"0" * (5 * 1024 * 1024), "supera 5 MB"),
], ids=["formato", "extension-falsa", "tamano"])
def test_evidencia_invalida(client, ia, nombre, contenido, mensaje):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, ("laptop", interp(servicio="laptop")))
    r = subir(client, h, conv["id"], nombre, contenido)
    assert r.status_code == 422 and mensaje in r.json()["detail"]


def test_descarga_de_evidencia_con_permisos(client, ia):
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, (
        "la PC 7 del lab 3 no prende",
        interp(servicio="soporte", datos={"tipo_falla": "equipo", "ubicacion": "Laboratorio 3", "equipo": "PC 7"},
               descripcion="El equipo no enciende"),
    ))
    ev_id = subir(client, h, conv["id"], "error.png", PNG).json()["evidencias"][0]["id"]
    conversar_en(client, h, ia, conv["id"], ("sí", interp(tipo="confirmar", servicio="soporte")))

    url = f"/evidencias/{ev_id}/archivo"
    r = client.get(url, headers=h)
    assert r.status_code == 200 and r.content == PNG
    assert client.get(url, headers=entrar(client, MANTENIMIENTO)).status_code == 200
    assert client.get(url, headers=entrar(client, REDES)).status_code == 404


# ---------------------------------------------------------------------
# Clasificador de intención propio
# ---------------------------------------------------------------------

def test_coinciden_gemini_y_clasificador(client, ia):
    con_clasificador("laptop", 0.97)
    conv = conversar(client, entrar(client, ALUMNO), ia, ("ocupo compu pa la clase", interp(servicio="laptop")))
    assert conv["servicio"]["clave"] == "laptop"
    assert "¿Para qué asignatura" in ultimo(conv)


def test_discrepancia_confiable_pide_aclaracion(client, ia):
    recibidos = con_clasificador("laptop", 0.97)
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, ("la lap que me prestaron no prende", interp(servicio="soporte")))
    assert conv["servicio"] is None
    assert "¿Tu solicitud es sobre Soporte técnico y redes o sobre Préstamo de laptops?" in ultimo(conv)

    # La respuesta la interpreta Gemini con el contexto; el clasificador no se vuelve a consultar
    conv = conversar_en(client, h, ia, conv["id"], (
        "es una falla, no prende", interp(servicio="soporte", datos={"tipo_falla": "equipo"}),
    ))
    assert conv["servicio"]["clave"] == "soporte"
    assert recibidos == ["la lap que me prestaron no prende"]


def test_servicio_que_el_clasificador_no_conoce_lo_decide_gemini(client, ia):
    # Simula un servicio dado de alta después del entrenamiento: el clasificador no tiene esa clase
    con_clasificador("laptop", 0.97, etiquetas=("correo", "laptop", "fuera_alcance"))
    conv = conversar(client, entrar(client, ALUMNO), ia, ("no hay internet en el laboratorio", interp(servicio="soporte")))
    assert conv["servicio"]["clave"] == "soporte"
    assert "¿Tu solicitud es sobre" not in ultimo(conv)


def test_discrepancia_con_baja_confianza_decide_gemini(client, ia):
    con_clasificador("laptop", 0.40)
    conv = conversar(client, entrar(client, ALUMNO), ia, ("no me sirve la red", interp(servicio="soporte")))
    assert conv["servicio"]["clave"] == "soporte"


def test_discrepancia_sobre_fuera_de_alcance(client, ia):
    con_clasificador("soporte", 0.97)
    conv = conversar(client, entrar(client, ALUMNO), ia, ("no puedo entrar al saes", interp(tipo="fuera_alcance")))
    assert "otro trámite que no atiende este asistente o sobre Soporte técnico y redes" in ultimo(conv)


def test_clasificador_solo_mientras_no_hay_servicio(client, ia):
    recibidos = con_clasificador("laptop", 0.95)
    h = entrar(client, ALUMNO)
    conv = conversar(client, h, ia, ("necesito una laptop", interp(servicio="laptop")))
    conversar_en(client, h, ia, conv["id"], ("es para redes", interp(servicio="laptop", datos={"asignatura": "Redes"})))
    assert recibidos == ["necesito una laptop"]


def test_se_registra_la_intencion_del_clasificador(client, ia):
    con_clasificador("soporte", 0.91)
    conversar(client, entrar(client, ALUMNO), ia, ("el wifi no agarra", interp(servicio="soporte", confianza=0.5)))
    m = client.get("/metricas", headers=entrar(client, "prueba.admin@ipn.mx")).json()["asistente"]
    assert m["confianza_promedio"] is not None


# ---------------------------------------------------------------------
# Modo básico: Gemini no disponible
# ---------------------------------------------------------------------

def test_modo_basico_completa_una_solicitud_sin_gemini(client, ia):
    """Si Gemini cae, BETO identifica el servicio y el asistente sigue pidiendo datos uno por uno."""
    con_clasificador("soporte", 0.95)
    ia.falla = True
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()

    def enviar(texto):
        r = client.post(f"/conversaciones/{conv['id']}/mensajes", json={"texto": texto}, headers=h)
        assert r.status_code == 200, r.text
        return r.json()

    c = enviar("la pc del lab 3 no prende")
    assert c["servicio"]["clave"] == "soporte"
    assert "modo básico" in ultimo(c) and "¿El problema es de conexión" in ultimo(c)
    c = enviar("es de equipo")
    assert "¿En qué laboratorio" in ultimo(c)
    c = enviar("Laboratorio 3")
    assert "¿Qué equipo es?" in ultimo(c)
    c = enviar("PC 07")
    assert "Área que la atenderá: Mantenimiento" in ultimo(c)
    assert "Descripción: la pc del lab 3 no prende" in ultimo(c)
    c = enviar("sí")
    assert c["estado"] == "ticket_generado"
    assert client.get(f"/tickets/{c['ticket_folio']}", headers=h).json()["datos"] == {
        "tipo_falla": "equipo", "ubicacion": "Laboratorio 3", "equipo": "PC 07",
    }


def test_modo_basico_valida_igual_los_datos(client, ia):
    con_clasificador("laptop", 0.95)
    ia.falla = True
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    url = f"/conversaciones/{conv['id']}/mensajes"
    client.post(url, json={"texto": "necesito una laptop"}, headers=h)
    client.post(url, json={"texto": "Redes"}, headers=h)
    client.post(url, json={"texto": "Martínez"}, headers=h)
    c = client.post(url, json={"texto": "cuando se pueda"}, headers=h).json()  # no es una fecha
    assert "Fecha: usa el formato AAAA-MM-DD" in ultimo(c)
    c = client.post(url, json={"texto": "mañana"}, headers=h).json()  # las reglas la convierten
    assert "¿A qué hora empieza la clase?" in ultimo(c)
    c = client.post(url, json={"texto": "a las 3"}, headers=h).json()
    assert "¿A qué hora la devolverías?" in ultimo(c)


class ExtractorFalso:
    """Marca los fragmentos indicados, como lo haría el extractor BETO."""

    entidades = {
        "FECHA": {"campo": "fecha", "tipo": "fecha"},
        "HORA_INICIO": {"campo": "hora_inicio", "tipo": "hora"},
        "HORA_FIN": {"campo": "hora_fin", "tipo": "hora"},
        "ASIGNATURA": {"campo": "asignatura", "tipo": "texto"},
        "DOCENTE": {"campo": "docente", "tipo": "texto"},
        "UBICACION": {"campo": "ubicacion", "tipo": "texto"},
        "EQUIPO": {"campo": "equipo", "tipo": "texto"},
        "FALLA_RED": {"campo": "tipo_falla", "tipo": "opcion", "valor": "red"},
        "FALLA_EQUIPO": {"campo": "tipo_falla", "tipo": "opcion", "valor": "equipo"},
    }

    def __init__(self, marcas: dict[str, list[tuple[str, str]]]):
        self.marcas, self.recibidos = marcas, []

    def extraer(self, texto):
        from app.ia.extractor import Entidad

        self.recibidos.append(texto)
        salida = []
        for fragmento, tipo in self.marcas.get(texto, []):
            i = texto.index(fragmento)
            salida.append(Entidad(tipo, i, i + len(fragmento), fragmento, 0.99))
        return salida


def con_extractor(marcas: dict[str, list[tuple[str, str]]]) -> ExtractorFalso:
    falso = ExtractorFalso(marcas)
    app.dependency_overrides[get_extractor] = lambda: falso
    return falso


def test_modo_basico_con_extractor_registra_varios_datos_de_un_mensaje(client, ia):
    """Sin Gemini, el extractor propio toma del primer mensaje todos los datos que trae."""
    con_clasificador("laptop", 0.95)
    texto = "laptop para Redes con Martínez el martes de 3 a 5"
    con_extractor({texto: [("Redes", "ASIGNATURA"), ("Martínez", "DOCENTE"), ("martes", "FECHA"),
                           ("3", "HORA_INICIO"), ("5", "HORA_FIN"), ("Redes", "FALLA_RED")]})
    ia.falla = True
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    c = client.post(f"/conversaciones/{conv['id']}/mensajes", json={"texto": texto}, headers=h).json()
    # Ya no pregunta asignatura, docente, fecha ni horas: pasa directo a la credencial.
    # La marca FALLA_RED no aplica al préstamo (no tiene ese campo) y se ignora.
    assert c["servicio"]["clave"] == "laptop"
    assert "Adjunta tu Credencial IPN vigente" in ultimo(c)


def test_modo_basico_con_extractor_en_una_respuesta(client, ia):
    """Una respuesta corta con varios datos llena todos; si no encuentra nada, se usa el texto completo."""
    con_clasificador("soporte", 0.95)
    con_extractor({
        "no hay internet": [("no hay internet", "FALLA_RED")],
        "lab 5 maquina 22": [("lab 5", "UBICACION"), ("maquina 22", "EQUIPO")],
    })
    ia.falla = True
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    url = f"/conversaciones/{conv['id']}/mensajes"
    c = client.post(url, json={"texto": "no hay internet"}, headers=h).json()
    assert "¿En qué laboratorio" in ultimo(c)  # el tipo de falla ya quedó registrado
    c = client.post(url, json={"texto": "lab 5 maquina 22"}, headers=h).json()
    assert "Área que la atenderá: Redes" in ultimo(c)
    c = client.post(url, json={"texto": "sí"}, headers=h).json()
    assert client.get(f"/tickets/{c['ticket_folio']}", headers=h).json()["datos"] == {
        "tipo_falla": "red", "ubicacion": "lab 5", "equipo": "maquina 22",
    }


def test_con_gemini_no_se_usa_el_extractor(client, ia):
    con_extractor({})
    falso = app.dependency_overrides[get_extractor]()
    h = entrar(client, ALUMNO)
    conversar(client, h, ia, ("necesito una laptop", interp(servicio="laptop")))
    assert falso.recibidos == []


def test_modo_basico_fuera_de_alcance_y_cancelar(client, ia):
    con_clasificador("fuera_alcance", 0.95)
    ia.falla = True
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    url = f"/conversaciones/{conv['id']}/mensajes"
    c = client.post(url, json={"texto": "dónde saco copias"}, headers=h).json()
    assert "no lo atiende este asistente" in ultimo(c)
    c = client.post(url, json={"texto": "ya no, cancela"}, headers=h).json()
    assert c["estado"] == "abandonada"


def test_sin_gemini_y_sin_clasificador_no_guarda_nada(client, ia):
    ia.falla = True
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    assert client.post(f"/conversaciones/{conv['id']}/mensajes", json={"texto": "hola"}, headers=h).status_code == 503


def test_modo_basico_respeta_el_campo_preguntado(client, ia):
    """«a las 9» responde a la hora de término aunque el extractor la etiquete como hora de inicio."""
    con_clasificador("laptop", 0.95)
    con_extractor({"a las 9": [("9", "HORA_INICIO")]})
    ia.falla = True
    h = entrar(client, ALUMNO)
    conv = client.post("/conversaciones", headers=h).json()
    url = f"/conversaciones/{conv['id']}/mensajes"
    for texto in ("necesito una laptop", "Redes", "Martínez", "mañana", "de 7"):
        c = client.post(url, json={"texto": texto}, headers=h).json()
    assert "¿A qué hora la devolverías?" in ultimo(c)
    c = client.post(url, json={"texto": "a las 9"}, headers=h).json()
    assert "Adjunta tu Credencial IPN vigente" in ultimo(c)
    subir(client, h, conv["id"], "credencial.jpg", JPG)
    c = client.post(url, json={"texto": "sí"}, headers=h).json()
    datos = client.get(f"/tickets/{c['ticket_folio']}", headers=h).json()["datos"]
    assert (datos["hora_inicio"], datos["hora_fin"]) == ("07:00", "09:00")


def test_hora_de_termino_debe_ser_posterior_a_la_de_inicio(client, ia):
    """RN-19: el asistente rechaza un horario invertido y vuelve a preguntar la hora de término."""
    h = entrar(client, ALUMNO)
    from datetime import date, timedelta
    datos = {"asignatura": "Redes", "docente": "Martínez", "fecha": (date.today() + timedelta(days=1)).isoformat(),
             "hora_inicio": "15:00", "hora_fin": "15:00"}
    conv = conversar(client, h, ia, ("laptop para Redes con Martínez mañana de 3 a 3",
                                     interp(servicio="laptop", datos=datos, descripcion="Préstamo")))
    assert "Hora de término: debe ser posterior a la hora de inicio" in ultimo(conv)
    assert "¿A qué hora la devolverías?" in ultimo(conv)

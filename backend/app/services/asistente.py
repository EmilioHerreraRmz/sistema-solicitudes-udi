"""Motor del asistente conversacional (RF-03 a RF-06, RF-08).

En cada mensaje: el modelo interpreta el texto, este módulo actualiza el
borrador de la solicitud con datos ya validados y decide el siguiente paso:
preguntar lo que falta, pedir un documento, mostrar el resumen o crear el ticket.
"""

import re
from datetime import date
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.config import get_settings
from app.ia import extractor as ext
from app.ia import normalizar
from app.ia.clasificador import Clasificador
from app.ia.interprete import ArticuloTexto, IAError, Interpretacion, Interprete, ParDato
from app.ia.privacidad import InterpreteConPrivacidad
from app.models import ArticuloConocimiento, CampoServicio, Conversacion, Evidencia, Mensaje, Servicio, Usuario
from app.services import evidencias as ev
from app.services import tickets as svc
from app.services.tickets import ReglaNegocioError

HISTORIAL_MAX = 12  # mensajes previos que se envían al modelo

# Palabras que el modelo a veces toma como valor aunque solo nombran el campo
# ("mi clase" no es el nombre de una asignatura). Se descartan antes de validar.
GENERICAS = {
    "clase", "materia", "asignatura", "profe", "profesor", "profesora", "maestro", "maestra", "docente",
    "equipo", "computadora", "compu", "laptop", "lap", "pc", "laboratorio", "lab", "salon", "salón", "edificio",
}


def borrador_vacio() -> dict:
    return {
        "servicio": None,
        "datos": {},
        "descripcion": None,
        "esperando_confirmacion": False,
        "pendiente": None,   # dato que se acaba de preguntar (lo usa el modo básico)
        "aclaracion": None,  # servicios en duda cuando BETO y Gemini no coinciden
    }


def servicios_activos(db: Session) -> list[Servicio]:
    return list(db.scalars(select(Servicio).where(Servicio.activo).order_by(Servicio.id)).all())


def catalogo_texto(servicios: list[Servicio]) -> str:
    """Descripción de los servicios para el modelo, generada desde la base de conocimiento (RNF-09)."""
    bloques = []
    for s in servicios:
        campos = []
        for c in s.campos:
            detalle = f"{c.clave} ({c.tipo}"
            if c.tipo == "opcion":
                detalle += ", valores: " + " | ".join(f"{o['valor']} = {o['etiqueta']}" for o in c.opciones or [])
            campos.append(detalle + ")")
        bloques.append(f"- {s.clave}: {s.nombre}. {s.descripcion}\n  Campos: {'; '.join(campos)}")
    return "\n".join(bloques)


def _lista_servicios(servicios: list[Servicio]) -> str:
    nombres = [s.nombre.lower() for s in servicios]
    return ", ".join(nombres[:-1]) + " y " + nombres[-1] if len(nombres) > 1 else "".join(nombres)


def _saludo(servicios: list[Servicio], usuario: Usuario) -> str:
    texto = (
        "Hola, soy el asistente virtual de la Unidad de Informática. "
        f"Puedo ayudarte con {_lista_servicios(servicios)}. Cuéntame qué necesitas."
    )
    if not usuario.cuenta_verificada:
        texto += " (Entraste con una cuenta personal; para otros servicios entra con tu correo institucional.)"
    return texto


def permitidos(servicios: list[Servicio], usuario: Usuario) -> list[Servicio]:
    """Servicios que el usuario puede solicitar: todos si su cuenta del IPN está verificada."""
    return [s for s in servicios if svc.disponible_para(s, usuario)]


def _agregar(conv: Conversacion, emisor: str, contenido: str, intencion=None, confianza=None) -> Mensaje:
    m = Mensaje(emisor=emisor, contenido=contenido, intencion=intencion, confianza=confianza)
    conv.mensajes.append(m)
    return m


def _guardar_borrador(conv: Conversacion, borrador: dict) -> None:
    conv.borrador = borrador
    flag_modified(conv, "borrador")


# ---------------------------------------------------------------------
# Siguiente paso
# ---------------------------------------------------------------------

def _valor_visible(campo: CampoServicio, valor) -> str:
    if campo.tipo == "opcion":
        return next((o["etiqueta"] for o in campo.opciones or [] if o["valor"] == valor), str(valor))
    return str(valor)


DESCRIPCION = "__descripcion__"


def _faltante(conv: Conversacion, servicio: Servicio, b: dict) -> tuple[str | None, str | None]:
    """Pregunta por el primer dato que falta, en el orden definido en la base de conocimiento.

    Devuelve (pregunta, clave del dato preguntado); (None, None) si no falta nada.
    """
    for campo in servicio.campos:
        if campo.obligatorio and campo.clave not in b["datos"]:
            if campo.tipo == "opcion":
                return f"{campo.pregunta} ({' / '.join(o['etiqueta'] for o in campo.opciones or [])})", campo.clave
            return campo.pregunta, campo.clave
    if not b["descripcion"]:
        return "Cuéntame brevemente qué necesitas o qué está fallando.", DESCRIPCION
    cubiertos = {e.requisito_id for e in conv.evidencias}
    for r in servicio.requisitos:
        if r.obligatorio and r.id not in cubiertos:
            formatos = " o ".join(f.upper() for f in r.formatos)
            return f"Adjunta tu {r.nombre} en {formatos} (máximo {r.tamano_max_mb} MB) con el botón de adjuntar.", None
    return None, None


def _resumen(db: Session, conv: Conversacion, servicio: Servicio, b: dict) -> str:
    area = svc.resolver_area(db, servicio, b["datos"])
    lineas = ["Revisa tu solicitud:", f"• Servicio: {servicio.nombre}", f"• Área que la atenderá: {area.nombre}"]
    for campo in servicio.campos:
        if campo.clave in b["datos"]:
            lineas.append(f"• {campo.etiqueta}: {_valor_visible(campo, b['datos'][campo.clave])}")
    lineas.append(f"• Descripción: {b['descripcion']}")
    if conv.evidencias:
        lineas.append("• Documentos: " + ", ".join(e.nombre_archivo for e in conv.evidencias))

    cubiertos = {e.requisito_id for e in conv.evidencias}
    opcionales = [r.nombre for r in servicio.requisitos if not r.obligatorio and r.id not in cubiertos]
    if opcionales:
        lineas.append(f"Si quieres, también puedes adjuntar: {', '.join(opcionales)} (opcional).")
    lineas.append("¿Está correcto? Responde «sí» para enviarla o dime qué quieres cambiar.")
    return "\n".join(lineas)


def _siguiente_paso(db: Session, conv: Conversacion, servicio: Servicio, b: dict) -> str:
    falta, b["pendiente"] = _faltante(conv, servicio, b)
    if falta:
        b["esperando_confirmacion"] = False
        return falta
    b["esperando_confirmacion"] = True
    return _resumen(db, conv, servicio, b)


# ---------------------------------------------------------------------
# Operaciones
# ---------------------------------------------------------------------

def iniciar(db: Session, usuario: Usuario) -> Conversacion:
    if not usuario.perfil_completo:
        raise ReglaNegocioError("Completa tu perfil (boleta y teléfono) antes de iniciar una solicitud")
    conv = Conversacion(usuario_id=usuario.id, estado="activa", borrador=borrador_vacio())
    db.add(conv)
    _agregar(conv, "asistente", _saludo(permitidos(servicios_activos(db), usuario), usuario))
    db.commit()
    db.refresh(conv)
    return conv


def procesar_mensaje(
    db: Session,
    conv: Conversacion,
    usuario: Usuario,
    texto: str,
    ia: Interprete,
    clasificador: Clasificador | None = None,
    extractor: ext.Extractor | None = None,
) -> None:
    """Interpreta el mensaje y agrega la respuesta.

    Gemini interpreta el mensaje. El clasificador propio (BETO) participa mientras
    aún no hay servicio identificado: como segunda opinión (si contradice a Gemini
    con confianza alta, se pide aclaración) y como respaldo si Gemini no responde.
    En ese modo básico, el extractor propio (BETO) toma del mensaje los datos de la
    solicitud. Si ningún modelo puede interpretar el mensaje, no se guarda nada.
    Los datos personales se ocultan antes de llegar al modelo externo (RNF-02).
    """
    ia = InterpreteConPrivacidad(ia, usuario)
    servicios = servicios_activos(db)  # Gemini conoce todos para reconocer lo que se pide
    por_clave = {s.clave: s for s in permitidos(servicios, usuario)}
    b = {**borrador_vacio(), **(conv.borrador or {})}
    historial = [(m.emisor, m.contenido) for m in conv.mensajes][-HISTORIAL_MAX:]
    umbral = get_settings().clasificador_umbral

    # Tras una pregunta de aclaración, la respuesta la interpreta Gemini con el contexto
    aclarando, b["aclaracion"] = b["aclaracion"], None
    pred = None
    if clasificador is not None and not b["servicio"] and not aclarando:
        pred = clasificador.predecir(texto)

    sin_gemini = False
    try:
        interp = ia.interpretar(catalogo_texto(servicios), b, historial, texto)
    except IAError:
        interp = _interpretar_sin_gemini(texto, b, pred, por_clave, umbral, extractor)
        if interp is None:
            raise
        sin_gemini = True

    # Se registra la intención del clasificador propio cuando se consultó (para evaluarlo, RNF-06)
    if pred is not None:
        intencion, confianza = pred.etiqueta, pred.confianza
    elif interp.servicio in por_clave:
        intencion, confianza = interp.servicio, interp.confianza
    elif interp.tipo == "fuera_alcance":
        intencion, confianza = "fuera_alcance", interp.confianza
    else:
        intencion, confianza = None, None
    _agregar(conv, "usuario", texto, intencion, Decimal(str(round(confianza, 3))) if confianza is not None else None)

    # Servicio que existe pero no está disponible para una cuenta personal sin verificar
    if not b["servicio"]:
        confiable = pred is not None and pred.confianza >= umbral
        restringido = next((
            s for s in servicios
            if s.clave not in por_clave and (s.clave == interp.servicio or (confiable and s.clave == pred.etiqueta))
        ), None)
        if restringido is not None:
            _agregar(conv, "asistente", (
                f"El trámite de {restringido.nombre} solo está disponible para cuentas del IPN. "
                "Entra con tu correo @alumno.ipn.mx o @ipn.mx para solicitarlo. "
                f"Con esta cuenta puedo ayudarte con {_lista_servicios(list(por_clave.values()))}."
            ))
            _guardar_borrador(conv, b)
            db.commit()
            return

    # Segunda opinión: si BETO contradice a Gemini con confianza alta, se pregunta en lugar de adivinar.
    # Solo opina sobre las clases con que se entrenó: un servicio dado de alta después (RNF-09) lo decide Gemini.
    if not sin_gemini and pred is not None and pred.confianza >= umbral and interp.tipo in ("solicitud", "fuera_alcance"):
        segun_gemini = interp.servicio if interp.servicio in por_clave else (
            "fuera_alcance" if interp.tipo == "fuera_alcance" else None
        )
        if segun_gemini and segun_gemini != pred.etiqueta and segun_gemini in clasificador.etiquetas:
            b["aclaracion"] = [segun_gemini, pred.etiqueta]
            _agregar(conv, "asistente", _pregunta_aclaracion(segun_gemini, pred.etiqueta, por_clave))
            _guardar_borrador(conv, b)
            db.commit()
            return

    respuesta = _decidir(db, conv, usuario, b, interp, por_clave, texto, historial, ia, sin_gemini)
    if sin_gemini and not b.get("aviso_modo_basico"):
        b["aviso_modo_basico"] = True
        respuesta = (
            "(El asistente funciona por ahora en modo básico: responde con frases breves y concretas.)\n\n"
            + respuesta
        )
    _agregar(conv, "asistente", respuesta)
    _guardar_borrador(conv, b)
    db.commit()


def _nombre_opcion(etiqueta: str, por_clave: dict[str, Servicio]) -> str:
    return por_clave[etiqueta].nombre if etiqueta in por_clave else "otro trámite que no atiende este asistente"


def _pregunta_aclaracion(a: str, b: str, por_clave: dict[str, Servicio]) -> str:
    return (
        "Quiero asegurarme de entenderte bien. "
        f"¿Tu solicitud es sobre {_nombre_opcion(a, por_clave)} o sobre {_nombre_opcion(b, por_clave)}?"
    )


# ---------------------------------------------------------------------
# Modo básico: sin Gemini
# ---------------------------------------------------------------------

_SI = re.compile(r"^\s*(s[ií]|correcto|ok|va|dale|claro|confirmo|env[ií]a(la)?|de acuerdo)\b", re.IGNORECASE)
_CANCELAR = re.compile(r"\b(cancela(r|la)?|ya no)\b", re.IGNORECASE)


def _interpretar_sin_gemini(
    texto: str, b: dict, pred, por_clave: dict[str, Servicio], umbral: float, extractor: ext.Extractor | None = None
) -> Interpretacion | None:
    """Interpretación sin Gemini, con los modelos propios y reglas.

    Sin servicio, lo identifica el clasificador propio. Los datos los toma el
    extractor propio del mensaje, de modo que «laptop para Redes el martes de 3 a 5»
    registra varios datos a la vez. Si el extractor no encuentra datos, el texto es
    el valor del dato que se acaba de preguntar. Si no hay forma de interpretar el
    mensaje, devuelve None.
    """
    if _CANCELAR.search(texto):
        return Interpretacion(tipo="cancelar", servicio=b["servicio"], confianza=1, datos=[], descripcion=None)
    if b["esperando_confirmacion"] and _SI.match(texto):
        return Interpretacion(tipo="confirmar", servicio=b["servicio"], confianza=1, datos=[], descripcion=None)

    if b["servicio"] in por_clave:
        servicio, pendiente = por_clave[b["servicio"]], b.get("pendiente")
        datos, descripcion = _datos_extraidos(extractor, servicio, texto), None
        if pendiente == DESCRIPCION:
            descripcion = texto
        elif pendiente and not datos:
            campo = next((c for c in servicio.campos if c.clave == pendiente), None)
            if campo is not None:
                datos = [ParDato(clave=pendiente, valor=_valor_por_texto(campo, texto))]
        elif pendiente and len(datos) == 1 and datos[0].clave != pendiente:
            # Un solo valor en respuesta a una pregunta concreta es el del campo preguntado, aunque el
            # extractor lo etiquete como otro del mismo tipo: «a las 9» a «¿A qué hora la devolverías?»
            tipos = {c.clave: c.tipo for c in servicio.campos}
            if tipos.get(datos[0].clave) == tipos.get(pendiente):
                datos = [ParDato(clave=pendiente, valor=datos[0].valor)]
        return Interpretacion(tipo="solicitud", servicio=b["servicio"], confianza=1, datos=datos, descripcion=descripcion)

    if pred is None:
        return None
    if pred.confianza >= umbral and pred.etiqueta in por_clave:
        datos = _datos_extraidos(extractor, por_clave[pred.etiqueta], texto)
        return Interpretacion(tipo="solicitud", servicio=pred.etiqueta, confianza=pred.confianza, datos=datos, descripcion=texto)
    if pred.confianza >= umbral and pred.etiqueta == "fuera_alcance":
        return Interpretacion(tipo="fuera_alcance", servicio=None, confianza=pred.confianza, datos=[], descripcion=None)
    return Interpretacion(tipo="solicitud", servicio=None, confianza=pred.confianza, datos=[], descripcion=None)


def _datos_extraidos(extractor: ext.Extractor | None, servicio: Servicio, texto: str) -> list[ParDato]:
    """Datos que el extractor propio encuentra en el mensaje, solo de los campos del servicio."""
    if extractor is None:
        return []
    campos = {c.clave: c.tipo for c in servicio.campos}
    datos = ext.a_datos(extractor.extraer(texto), extractor.entidades, campos, date.today())
    return [ParDato(clave=k, valor=v) for k, v in datos.items()]


def _valor_por_texto(campo: CampoServicio, texto: str) -> str:
    """Valor del dato preguntado cuando la respuesta es el texto completo.

    Fechas y horas se convierten con reglas («el martes» → AAAA-MM-DD); en campos
    de opción se acepta el valor o la etiqueta escritos por el usuario. Lo que no
    se reconoce se devuelve tal cual y la validación vuelve a preguntar.
    """
    if campo.tipo == "fecha":
        return normalizar.fecha(texto, date.today()) or texto.strip()
    if campo.tipo == "hora":
        return normalizar.hora(texto) or texto.strip()
    if campo.tipo != "opcion":
        return texto.strip()
    palabras = set(re.findall(r"\w+", texto.lower()))
    coincidencias = [
        o["valor"] for o in campo.opciones or []
        if o["valor"].lower() in palabras
        or palabras & {p for p in re.findall(r"\w+", o["etiqueta"].lower()) if len(p) > 3}
    ]
    # Solo si apunta a una única opción; si no, se devuelve tal cual y la validación vuelve a preguntar
    return coincidencias[0] if len(coincidencias) == 1 else texto.strip()


def _decidir(
    db: Session,
    conv: Conversacion,
    usuario: Usuario,
    b: dict,
    interp: Interpretacion,
    por_clave: dict[str, Servicio],
    texto: str,
    historial: list[tuple[str, str]],
    ia: Interprete,
    sin_gemini: bool = False,
) -> str:
    if interp.tipo == "cancelar":
        conv.estado = "abandonada"
        b["esperando_confirmacion"] = False
        return "De acuerdo, cancelé esta solicitud. Si necesitas algo más, inicia una nueva conversación."

    if interp.tipo == "confirmar" and b["esperando_confirmacion"]:
        return _crear_ticket(db, conv, usuario, b, por_clave[b["servicio"]])

    partes: list[str] = []

    # Servicio identificado o cambiado
    nuevo = interp.servicio if interp.servicio in por_clave else None
    if nuevo and nuevo != b["servicio"] and (abierto := svc.ticket_abierto(db, usuario.id, por_clave[nuevo].id)):
        return (
            f"Ya tienes una solicitud abierta de {por_clave[nuevo].nombre} con el folio {abierto.folio} "
            f"({abierto.estado.value.replace('_', ' ')}). Puedes darle seguimiento o agregar un comentario en «Mis solicitudes»."
        )
    if nuevo and nuevo != b["servicio"]:
        if b["servicio"]:
            partes.append(f"De acuerdo, cambio tu solicitud a {por_clave[nuevo].nombre}.")
            b["datos"], b["descripcion"] = {}, None
            ev.descartar_todas(db, conv)
        else:
            partes.append(f"Entendido, te ayudo con: {por_clave[nuevo].nombre}.")
        b["servicio"] = nuevo
        conv.servicio_id = por_clave[nuevo].id
        b["esperando_confirmacion"] = False
    servicio = por_clave.get(b["servicio"])

    # Datos extraídos: solo se guardan los que pasan la validación del servicio
    errores: list[str] = []
    if servicio is not None:
        campos = {c.clave: c for c in servicio.campos}
        # Si el administrador eliminó un campo durante la conversación, se descarta su valor
        b["datos"] = {k: v for k, v in b["datos"].items() if k in campos}
        # Datos que ya se conocen por el perfil (p. ej. el correo alterno de quien entró con Gmail)
        b["datos"] = svc.autollenar(servicio, usuario, b["datos"])
        for par in interp.datos:
            campo = campos.get(par.clave)
            if campo is None or (campo.tipo == "texto" and par.valor.strip().lower() in GENERICAS):
                continue
            try:
                b["datos"][par.clave] = svc.validar_campo(campo, _convertir(campo, par.valor))
                b["esperando_confirmacion"] = False
            except ReglaNegocioError as e:
                errores.append(str(e))
        try:
            svc.validar_horario(b["datos"])
        except ReglaNegocioError as e:
            # Se descarta la hora de término para volver a preguntarla
            errores.append(str(e))
            b["datos"].pop("hora_fin", None)
        if interp.descripcion:
            if _parece_corrupta(interp.descripcion):
                # Respaldo ante una salida defectuosa del modelo: las palabras del usuario
                b["descripcion"] = b["descripcion"] or texto
            else:
                b["descripcion"] = interp.descripcion.strip()
        if interp.tipo == "corregir":
            b["esperando_confirmacion"] = False

    # Preguntas y orientación con la base de conocimiento (RF-06)
    if interp.tipo in ("pregunta", "fuera_alcance"):
        if sin_gemini:
            partes.append("Ese trámite no lo atiende este asistente. Para otros servicios acude a la Unidad de Informática.")
        else:
            partes.append(ia.responder(texto, _articulos(db), historial))
    elif interp.tipo == "saludo" and servicio is None:
        partes.append(f"¿En qué te puedo ayudar? Puedo apoyarte con {_lista_servicios(list(por_clave.values()))}.")

    if errores:
        partes.append("No pude registrar un dato: " + "; ".join(errores) + ".")

    if servicio is not None:
        if b["esperando_confirmacion"] and interp.tipo == "pregunta":
            partes.append("Cuando estés listo, responde «sí» para enviar tu solicitud.")
        else:
            partes.append(_siguiente_paso(db, conv, servicio, b))
    elif interp.tipo in ("solicitud", "corregir", "confirmar"):
        partes.append(
            f"Aún no identifico qué servicio necesitas. Puedo ayudarte con {_lista_servicios(list(por_clave.values()))}. "
            "¿Cuál de ellos es?"
        )

    return "\n\n".join(partes)


def _convertir(campo: CampoServicio, valor: str):
    if campo.tipo != "numero":
        return valor
    try:
        return int(valor)
    except ValueError:
        try:
            return float(valor)
        except ValueError:
            return valor  # validar_campo devuelve el error


# Una letra, un dígito y otra letra en la misma palabra ("h3jas"): el modelo
# ocasionalmente altera letras al resumir y la descripción es lo que lee el personal.
_LETRA_DIGITO_LETRA = re.compile(r"[a-záéíóúüñ][0-9][a-záéíóúüñ]", re.IGNORECASE)


def _parece_corrupta(texto: str) -> bool:
    return bool(_LETRA_DIGITO_LETRA.search(texto))


def _articulos(db: Session) -> list[ArticuloTexto]:
    filas = db.scalars(select(ArticuloConocimiento).where(ArticuloConocimiento.activo)).all()
    return [ArticuloTexto(titulo=a.titulo, contenido=a.contenido) for a in filas]


def _crear_ticket(db: Session, conv: Conversacion, usuario: Usuario, b: dict, servicio: Servicio) -> str:
    try:
        ticket = svc.crear_ticket(db, usuario, servicio.clave, b["descripcion"], b["datos"], conversacion_id=conv.id)
    except ReglaNegocioError as e:
        b["esperando_confirmacion"] = False
        return f"No pude registrar la solicitud: {e}"

    db.execute(update(Evidencia).where(Evidencia.conversacion_id == conv.id).values(ticket_id=ticket.id))
    conv.estado = "ticket_generado"
    b["esperando_confirmacion"] = False
    return (
        f"Listo, registré tu solicitud con el folio {ticket.folio}. "
        f"La atenderá el área de {ticket.area.nombre} y te avisaremos cada vez que cambie de estado. "
        "Puedes seguir su avance en «Mis solicitudes»."
    )


def tras_evidencia(db: Session, conv: Conversacion, evidencia: Evidencia) -> None:
    """Después de subir un archivo, el asistente continúa sin llamar al modelo."""
    b = {**borrador_vacio(), **(conv.borrador or {})}
    servicio = db.get(Servicio, conv.servicio_id)
    if servicio is not None:
        b["datos"] = svc.autollenar(servicio, db.get(Usuario, conv.usuario_id), b["datos"])
    respuesta = f"Recibí tu archivo «{evidencia.nombre_archivo}»."
    if servicio is not None:
        respuesta += "\n\n" + _siguiente_paso(db, conv, servicio, b)
    _agregar(conv, "asistente", respuesta)
    _guardar_borrador(conv, b)
    db.commit()

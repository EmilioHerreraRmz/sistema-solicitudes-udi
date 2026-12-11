"""Conjunto de prueba difícil del extractor, escrito a mano.

Frases cortas, con jerga, faltas de ortografía, datos en desorden y casos
ambiguos, además de las siete frases reales de la entrevista con la UDI. Nunca
se usan para entrenar.

Uso:  python prueba_dificil_extractor.py
Salida: datos/extractor_prueba_dificil.jsonl
"""

from extractor_comun import alinear, guardar

# (texto, [(fragmento, tipo)], origen)
FRASES = [
    # Frases reales de la entrevista
    ("No puedo entrar a mi correo", [], "entrevista"),
    ("Se me olvidó mi contraseña", [("Se me olvidó mi contraseña", "TRAMITE_CONTRASENA")], "entrevista"),
    ("Necesito una compu para mi clase de las 3", [("3", "HORA_INICIO")], "entrevista"),
    ("No me conecta la red del laboratorio", [("No me conecta la red", "FALLA_RED")], "entrevista"),
    ("El WiFi no agarra", [("El WiFi no agarra", "FALLA_RED")], "entrevista"),
    ("La lap no prende", [("no prende", "FALLA_EQUIPO")], "entrevista"),
    ("No abre el software de la materia", [("No abre el software", "FALLA_EQUIPO")], "entrevista"),
    # Préstamo de laptop
    ("ocupo maquina pa la practica de las 7", [("7", "HORA_INICIO")], "manual"),
    ("lap pal jueves 10 a 12 redes con chavez",
     [("jueves", "FECHA"), ("10", "HORA_INICIO"), ("12", "HORA_FIN"), ("redes", "ASIGNATURA"), ("chavez", "DOCENTE")], "manual"),
    ("me prestan compu mañana? tengo PLN a las 4 con la dra Salinas",
     [("mañana", "FECHA"), ("PLN", "ASIGNATURA"), ("4", "HORA_INICIO"), ("Salinas", "DOCENTE")], "manual"),
    ("necesito laptop el 20 de nov de 13:00 a 15:00",
     [("20 de nov", "FECHA"), ("13:00", "HORA_INICIO"), ("15:00", "HORA_FIN")], "manual"),
    ("para bases de datos, profe Ortega, el lunes", [("bases de datos", "ASIGNATURA"), ("Ortega", "DOCENTE"), ("lunes", "FECHA")], "manual"),
    ("de 8:30 a 10", [("8:30", "HORA_INICIO"), ("10", "HORA_FIN")], "manual"),
    ("hasta las 6 la regreso", [("6", "HORA_FIN")], "manual"),
    ("el viernes", [("viernes", "FECHA")], "manual"),
    ("Calculo aplicado", [("Calculo aplicado", "ASIGNATURA")], "manual"),
    ("con la maestra Itzel Ramos", [("Itzel Ramos", "DOCENTE")], "manual"),
    ("pasado mañana a las once", [("pasado mañana", "FECHA"), ("once", "HORA_INICIO")], "manual"),
    ("Buen día, solicito un equipo portátil para la sesión de Aprendizaje de Máquina del 3/12, de 9 a 11 h.",
     [("Aprendizaje de Máquina", "ASIGNATURA"), ("3/12", "FECHA"), ("9", "HORA_INICIO"), ("11 h", "HORA_FIN")], "manual"),
    ("hoy en la tarde como a las 5", [("hoy", "FECHA"), ("5", "HORA_INICIO")], "manual"),
    ("una compu pa sistemas distribuidos hoy de 1 a 3", [("sistemas distribuidos", "ASIGNATURA"), ("hoy", "FECHA"), ("1", "HORA_INICIO"), ("3", "HORA_FIN")], "manual"),
    ("mi clase es con el profe y es mañana", [("mañana", "FECHA")], "manual"),
    ("la de compiladores", [("compiladores", "ASIGNATURA")], "manual"),
    ("el martes de 7 a 8:30", [("martes", "FECHA"), ("7", "HORA_INICIO"), ("8:30", "HORA_FIN")], "manual"),
    # Soporte técnico
    ("la pc 12 del lab 3 no prende", [("pc 12", "EQUIPO"), ("lab 3", "UBICACION"), ("no prende", "FALLA_EQUIPO")], "manual"),
    ("no hay internet en el 2104", [("no hay internet", "FALLA_RED"), ("2104", "UBICACION")], "manual"),
    ("se congela la compu 7 del laboratorio de redes", [("se congela", "FALLA_EQUIPO"), ("compu 7", "EQUIPO"), ("laboratorio de redes", "UBICACION")], "manual"),
    ("lab 5 maquina 22", [("lab 5", "UBICACION"), ("maquina 22", "EQUIPO")], "manual"),
    ("la ip es 10.100.4.25", [("10.100.4.25", "EQUIPO")], "manual"),
    ("en la biblioteca el wifi esta lentisimo", [("biblioteca", "UBICACION"), ("el wifi esta lentisimo", "FALLA_RED")], "manual"),
    ("no jala el matlab en la 14", [("no jala el matlab", "FALLA_EQUIPO"), ("14", "EQUIPO")], "manual"),
    ("es de red", [("red", "FALLA_RED")], "manual"),
    ("es la computadora", [("computadora", "FALLA_EQUIPO")], "manual"),
    ("La lap que me prestaron no prende", [("no prende", "FALLA_EQUIPO")], "manual"),
    ("salon 1105, el proyector no da imagen", [("salon 1105", "UBICACION"), ("no da imagen", "FALLA_EQUIPO")], "manual"),
    ("pantalla azul en la de inventario 45871", [("pantalla azul", "FALLA_EQUIPO"), ("inventario 45871", "EQUIPO")], "manual"),
    ("edificio 3 tercer piso sin red desde la mañana", [("edificio 3 tercer piso", "UBICACION"), ("sin red", "FALLA_RED")], "manual"),
    ("el cable de red del lab 2 no sirve", [("el cable de red", "FALLA_RED"), ("lab 2", "UBICACION")], "manual"),
    ("La PC-08 del laboratorio de sistemas no reconoce el teclado",
     [("PC-08", "EQUIPO"), ("laboratorio de sistemas", "UBICACION"), ("no reconoce el teclado", "FALLA_EQUIPO")], "manual"),
    ("no me deja conectarme a la red ESCOM", [("no me deja conectarme a la red", "FALLA_RED")], "manual"),
    # Correo institucional
    ("me bloquearon el correo", [("me bloquearon", "TRAMITE_BLOQUEO")], "manual"),
    ("no me acuerdo de la contra del institucional", [("no me acuerdo de la contra", "TRAMITE_CONTRASENA")], "manual"),
    ("soy de nuevo ingreso y no tengo correo", [("no tengo correo", "TRAMITE_NUEVA")], "manual"),
    ("dice cuenta suspendida", [("cuenta suspendida", "TRAMITE_BLOQUEO")], "manual"),
    ("perdi mi contraseña y el codigo de verificacion no me llega", [("perdi mi contraseña", "TRAMITE_CONTRASENA")], "manual"),
    ("quiero que me den de alta mi cuenta @alumno", [("me den de alta mi cuenta", "TRAMITE_NUEVA")], "manual"),
    ("bloqueada", [("bloqueada", "TRAMITE_BLOQUEO")], "manual"),
    ("la nueva", [("nueva", "TRAMITE_NUEVA")], "manual"),
    # Fuera de alcance y mensajes sin datos
    ("cuando abren inscripciones", [], "manual"),
    ("necesito una constancia para el viernes", [("viernes", "FECHA")], "manual"),
    ("hola buenas tardes", [], "manual"),
    ("si", [], "manual"),
    ("gracias!!", [], "manual"),
    ("a que hora cierran la udi", [], "manual"),
    ("no puedo entrar al saes", [], "manual"),
    ("el profe no ha subido calificaciones", [], "manual"),
]


def main() -> None:
    ejemplos = []
    for texto, fragmentos, origen in FRASES:
        entidades = alinear(texto, fragmentos)
        if entidades is None:
            raise ValueError(f"Anotación que no aparece en el texto: {texto!r}")
        ejemplos.append({"texto": texto, "entidades": entidades, "origen": origen})
    guardar("extractor_prueba_dificil.jsonl", ejemplos)
    print(f"{len(ejemplos)} frases, {sum(len(e['entidades']) for e in ejemplos)} entidades")


if __name__ == "__main__":
    main()

-- =====================================================================
-- Datos semilla: áreas, servicios de la PoC y base de conocimiento.
-- Se basan en el levantamiento de requerimientos con la UDI.
-- Los ids se resuelven por clave para no depender del orden de inserción.
-- =====================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- ---------------------------------------------------------------------
-- Áreas de la UDI (levantamiento manual, sección 1)
-- ---------------------------------------------------------------------

INSERT INTO area (clave, nombre) VALUES
    ('correo',        'Correo institucional'),
    ('prestamos',     'Préstamos'),
    ('mantenimiento', 'Mantenimiento'),
    ('redes',         'Redes');

-- ---------------------------------------------------------------------
-- Servicios de la prueba de concepto
-- ---------------------------------------------------------------------

INSERT INTO servicio (clave, nombre, descripcion, area_id, permite_cuenta_personal) VALUES
    -- Único servicio disponible con cuenta personal de Google: quien no puede entrar a su correo
    ('correo',
     'Correo institucional',
     'Atención a bloqueos, pérdida de contraseña o creación de cuentas de correo institucional en los dominios @alumno.ipn.mx e @ipn.mx.',
     (SELECT id FROM area WHERE clave = 'correo'), true),
    ('laptop',
     'Préstamo de laptops',
     'Solicitud y asignación temporal de computadoras portátiles para actividades académicas dentro del plantel.',
     (SELECT id FROM area WHERE clave = 'prestamos'), false),
    ('soporte',
     'Soporte técnico y redes',
     'Atención a fallas de conectividad a la red institucional, fallas de equipos en laboratorios y problemas con el software de las materias.',
     NULL, false);  -- el área la define el campo tipo_falla

-- ---------------------------------------------------------------------
-- Campos que recopila el asistente por servicio (RF-05).
-- Nombre, boleta, correo y teléfono vienen del perfil del usuario;
-- la descripción del problema es una columna común de ticket.
-- ---------------------------------------------------------------------

-- Correo institucional. La cuenta afectada y el correo alterno se llenan solos desde
-- el perfil cuando se conocen (autollenado); el alterno solo se pregunta a quien
-- entra con su cuenta institucional.
INSERT INTO campo_servicio (servicio_id, clave, etiqueta, tipo, obligatorio, opciones, pregunta, orden, autollenado)
SELECT s.id, c.clave, c.etiqueta, c.tipo, c.obligatorio, c.opciones::jsonb, c.pregunta, c.orden, c.autollenado
FROM servicio s
CROSS JOIN (VALUES
    ('tipo_tramite', 'Tipo de trámite', 'opcion', true,
     '[{"valor": "bloqueo", "etiqueta": "Cuenta bloqueada"},
       {"valor": "contrasena", "etiqueta": "Contraseña olvidada"},
       {"valor": "cuenta_nueva", "etiqueta": "Creación de cuenta"}]',
     '¿Tu cuenta está bloqueada, olvidaste la contraseña o necesitas una cuenta nueva?', 1, NULL),
    ('cuenta_afectada', 'Cuenta institucional', 'texto', false, NULL,
     '¿Cuál es tu correo institucional?', 2, 'correo_institucional'),
    ('correo_alterno', 'Correo alterno', 'texto', true, NULL,
     '¿A qué correo personal te podemos enviar la información de acceso?', 3, 'correo_contacto')
) AS c (clave, etiqueta, tipo, obligatorio, opciones, pregunta, orden, autollenado)
WHERE s.clave = 'correo';

-- Préstamo de laptops
INSERT INTO campo_servicio (servicio_id, clave, etiqueta, tipo, obligatorio, opciones, pregunta, orden)
SELECT s.id, c.clave, c.etiqueta, c.tipo, c.obligatorio, c.opciones::jsonb, c.pregunta, c.orden
FROM servicio s
CROSS JOIN (VALUES
    ('asignatura',  'Asignatura',       'texto', true, NULL, '¿Para qué asignatura necesitas la laptop?', 1),
    ('docente',     'Docente a cargo',  'texto', true, NULL, '¿Qué docente imparte la clase?', 2),
    ('fecha',       'Fecha',            'fecha', true, NULL, '¿Qué día la necesitas?', 3),
    ('hora_inicio', 'Hora de inicio',   'hora',  true, NULL, '¿A qué hora empieza la clase?', 4),
    ('hora_fin',    'Hora de término',  'hora',  true, NULL, '¿A qué hora la devolverías?', 5)
) AS c (clave, etiqueta, tipo, obligatorio, opciones, pregunta, orden)
WHERE s.clave = 'laptop';

-- Soporte técnico y redes: tipo_falla decide el área del ticket
INSERT INTO campo_servicio (servicio_id, clave, etiqueta, tipo, obligatorio, opciones, pregunta, orden)
SELECT s.id, c.clave, c.etiqueta, c.tipo, c.obligatorio, c.opciones::jsonb, c.pregunta, c.orden
FROM servicio s
CROSS JOIN (VALUES
    ('tipo_falla', 'Tipo de falla', 'opcion', true,
     '[{"valor": "red", "etiqueta": "Red o internet", "area": "redes"},
       {"valor": "equipo", "etiqueta": "Equipo o software", "area": "mantenimiento"}]',
     '¿El problema es de conexión a la red o internet, o de un equipo o programa?', 1),
    ('ubicacion', 'Ubicación o laboratorio', 'texto', true, NULL,
     '¿En qué laboratorio, salón o edificio ocurre?', 2),
    ('equipo', 'Equipo o IP', 'texto', true, NULL,
     '¿Qué equipo es? Puede ser el número de inventario, el número de PC del laboratorio o la IP.', 3)
) AS c (clave, etiqueta, tipo, obligatorio, opciones, pregunta, orden)
WHERE s.clave = 'soporte';

-- ---------------------------------------------------------------------
-- Evidencias requeridas (RF-07, matriz de requisitos de la entrevista)
-- ---------------------------------------------------------------------

INSERT INTO requisito_evidencia (servicio_id, nombre, formatos, tamano_max_mb, obligatorio)
VALUES
    ((SELECT id FROM servicio WHERE clave = 'correo'),
     'Credencial IPN o INE', ARRAY['pdf', 'jpg'], 5, true),
    ((SELECT id FROM servicio WHERE clave = 'laptop'),
     'Credencial IPN vigente', ARRAY['pdf', 'jpg'], 5, true),
    -- Opcional: una falla física (p. ej. un equipo que no enciende) no siempre permite una captura
    ((SELECT id FROM servicio WHERE clave = 'soporte'),
     'Captura de pantalla del error', ARRAY['png', 'jpg'], 5, false);

-- ---------------------------------------------------------------------
-- Artículos de la base de conocimiento (RF-06).
-- Solo contienen información confirmada en la entrevista; se amplían
-- cuando la UDI comparta sus manuales de procedimientos.
-- ---------------------------------------------------------------------

INSERT INTO articulo_conocimiento (servicio_id, titulo, contenido) VALUES
    ((SELECT id FROM servicio WHERE clave = 'correo'),
     'Requisitos para trámites de correo institucional',
     'La UDI atiende cuentas bloqueadas, contraseñas olvidadas y creación de cuentas en los dominios @alumno.ipn.mx e @ipn.mx. '
     'Se necesita la boleta o número de empleado, un correo alterno, un teléfono de contacto y una identificación oficial '
     '(credencial IPN o INE) en PDF o JPG. El solicitante debe ser alumno o personal activo de ESCOM, y la UDI verifica '
     'que quien solicita el trámite sea el titular de la identificación.'),
    ((SELECT id FROM servicio WHERE clave = 'laptop'),
     'Requisitos para el préstamo de laptops',
     'Las laptops se prestan de forma temporal para actividades académicas dentro del plantel. '
     'Se necesita la boleta, la asignatura, el docente a cargo, la fecha y el horario de uso, '
     'además de la credencial IPN vigente en PDF o JPG.'),
    ((SELECT id FROM servicio WHERE clave = 'soporte'),
     'Cómo reportar una falla técnica o de red',
     'Se atienden fallas de conexión a la red institucional, fallas de equipos en laboratorios y problemas con el software de las materias. '
     'Las fallas de red las atiende el área de Redes y las de equipo o software el área de Mantenimiento. '
     'Indica la ubicación o laboratorio, el equipo o su IP y una descripción de la falla. '
     'Si es posible, adjunta una captura de pantalla del error en PNG o JPG.'),
    (NULL,
     'Servicios que no se tramitan por el asistente',
     'El asistente atiende correo institucional, préstamo de laptops y soporte técnico o de redes. '
     'Otros servicios de la UDI, como el préstamo de laboratorios, el mantenimiento de impresoras o la instalación de equipos, '
     'se solicitan directamente en la Unidad de Informática.'),
    (NULL,
     'Estados de una solicitud',
     'Cada solicitud pasa por estos estados: Recibida (registrada en el sistema), En revisión (el personal valida la información), '
     'En proceso (el trámite se está atendiendo) y Concluida (el servicio se otorgó). '
     'Una solicitud se cancela si no cumple los requisitos o la documentación no es válida. '
     'El avance se consulta en "Mis solicitudes" y se notifica por correo.');

-- ---------------------------------------------------------------------
-- Ejemplos iniciales para el clasificador de intención.
-- Frases de la entrevista con la UDI más variaciones redactadas a mano;
-- se marcan como sintéticas hasta contar con el histórico de correos.
-- Los ejemplos de prueba (RNF-06) deben venir de usuarios reales.
-- ---------------------------------------------------------------------

INSERT INTO ejemplo_entrenamiento (texto, servicio_id, origen, conjunto)
SELECT e.texto, (SELECT id FROM servicio WHERE clave = e.servicio), 'sintetico', 'entrenamiento'
FROM (VALUES
    ('No puedo entrar a mi correo', 'correo'),
    ('Se me olvidó mi contraseña', 'correo'),
    ('Mi correo institucional dice que la cuenta está bloqueada', 'correo'),
    ('Necesito que me den de alta mi correo del IPN', 'correo'),
    ('No me llega el código para recuperar mi cuenta de alumno.ipn.mx', 'correo'),
    ('Ya intenté cambiar la contraseña del correo y no me deja', 'correo'),

    ('Necesito una compu para mi clase de las 3', 'laptop'),
    ('¿Me pueden prestar una laptop para el laboratorio?', 'laptop'),
    ('Quiero pedir prestada una computadora portátil para mañana', 'laptop'),
    ('El profe nos pidió traer lap y no tengo, ¿prestan?', 'laptop'),
    ('¿Cómo solicito el préstamo de un equipo para mi clase?', 'laptop'),
    ('Ocupo una laptop de 10 a 12 para una práctica', 'laptop'),

    ('No me conecta la red del laboratorio', 'soporte'),
    ('El WiFi no agarra', 'soporte'),
    ('La lap no prende', 'soporte'),
    ('No abre el software de la materia', 'soporte'),
    ('La computadora del laboratorio se congela a cada rato', 'soporte'),
    ('No hay internet en el edificio 2', 'soporte'),

    ('¿Dónde puedo sacar copias?', NULL),
    ('¿Cuándo son las inscripciones?', NULL),
    ('Quiero apartar un laboratorio completo para mi grupo', NULL),
    ('La impresora de la biblioteca no imprime', NULL),
    ('¿Cuál es el horario de la cafetería?', NULL),
    ('Necesito mi constancia de estudios', NULL)
) AS e (texto, servicio);

COMMIT;

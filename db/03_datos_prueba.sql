-- =====================================================================
-- Datos de prueba para desarrollo local. NO cargar en un entorno real.
-- Usuarios ficticios: google_sub empieza con "prueba-" porque no vienen
-- de Google; el backend debe permitir un inicio de sesión simulado en
-- desarrollo o vincular la cuenta por correo en el primer ingreso real.
-- =====================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- ---------------------------------------------------------------------
-- Usuarios: 1 administrador, 1 persona por área y 2 solicitantes
-- ---------------------------------------------------------------------

INSERT INTO usuario (google_sub, correo, nombre, boleta_empleado, telefono, rol) VALUES
    ('prueba-admin',     'prueba.admin@ipn.mx',          'Administrador de Prueba',  'EMP0001', '5500000001', 'administrador'),
    ('prueba-correo',    'prueba.correo@ipn.mx',         'Personal Correo Prueba',   'EMP0002', '5500000002', 'personal'),
    ('prueba-prestamos', 'prueba.prestamos@ipn.mx',      'Personal Préstamos Prueba','EMP0003', '5500000003', 'personal'),
    ('prueba-manten',    'prueba.mantenimiento@ipn.mx',  'Personal Mantenimiento Prueba', 'EMP0004', '5500000004', 'personal'),
    ('prueba-redes',     'prueba.redes@ipn.mx',          'Personal Redes Prueba',    'EMP0005', '5500000005', 'personal'),
    ('prueba-alumno1',   'prueba.alumno1@alumno.ipn.mx', 'Alumno Uno Prueba',        '2026000001', '5500000006', 'solicitante'),
    ('prueba-alumno2',   'prueba.alumno2@alumno.ipn.mx', 'Alumno Dos Prueba',        NULL, NULL, 'solicitante'), -- perfil incompleto
    -- Cuenta personal (example.com es un dominio reservado para pruebas); declara su correo institucional
    ('prueba-externo',   'prueba.externo@example.com',   'Alumno Externo Prueba',    '2026000003', '5500000007', 'solicitante');

UPDATE usuario SET correo_institucional = 'prueba.externo@alumno.ipn.mx' WHERE google_sub = 'prueba-externo';

INSERT INTO usuario_area (usuario_id, area_id)
SELECT u.id, a.id
FROM (VALUES
    ('prueba-correo',    'correo'),
    ('prueba-prestamos', 'prestamos'),
    ('prueba-manten',    'mantenimiento'),
    ('prueba-redes',     'redes')
) AS x (sub, area)
JOIN usuario u ON u.google_sub = x.sub
JOIN area a    ON a.clave = x.area;

-- ---------------------------------------------------------------------
-- Ticket 1: préstamo de laptop recién registrado (estado recibida)
-- ---------------------------------------------------------------------

WITH conv AS (
    INSERT INTO conversacion (usuario_id, servicio_id, estado)
    SELECT u.id, s.id, 'ticket_generado'
    FROM usuario u, servicio s
    WHERE u.google_sub = 'prueba-alumno1' AND s.clave = 'laptop'
    RETURNING id, usuario_id, servicio_id
), msgs AS (
    INSERT INTO mensaje (conversacion_id, emisor, contenido, intencion, confianza)
    SELECT conv.id, m.emisor, m.contenido, m.intencion, m.confianza
    FROM conv
    CROSS JOIN (VALUES
        ('usuario',   'Necesito una compu para mi clase de las 3', 'laptop', 0.940),
        ('asistente', '¿Para qué asignatura necesitas la laptop?', NULL, NULL),
        ('usuario',   'Redes de computadoras con el profe Martínez, de 3 a 5', 'laptop', 0.610)
    ) AS m (emisor, contenido, intencion, confianza)
), t AS (
    INSERT INTO ticket (solicitante_id, servicio_id, area_id, conversacion_id, descripcion, datos)
    SELECT conv.usuario_id, conv.servicio_id, a.id, conv.id,
           'Préstamo de laptop para la clase de Redes de computadoras.',
           '{"asignatura": "Redes de computadoras", "docente": "Martínez",
             "fecha": "2026-10-20", "hora_inicio": "15:00", "hora_fin": "17:00"}'::jsonb
    FROM conv, area a
    WHERE a.clave = 'prestamos'
    RETURNING id
)
INSERT INTO historial_estado (ticket_id, estado_anterior, estado_nuevo, usuario_id, nota)
SELECT t.id, NULL, 'recibida', NULL, 'Solicitud generada por el asistente'
FROM t;

-- ---------------------------------------------------------------------
-- Ticket 2: falla de red atendida y concluida (recorre todos los estados)
-- ---------------------------------------------------------------------

WITH conv AS (
    INSERT INTO conversacion (usuario_id, servicio_id, estado, iniciada_en)
    SELECT u.id, s.id, 'ticket_generado', now() - interval '2 days'
    FROM usuario u, servicio s
    WHERE u.google_sub = 'prueba-alumno1' AND s.clave = 'soporte'
    RETURNING id, usuario_id, servicio_id
), t AS (
    INSERT INTO ticket (solicitante_id, servicio_id, area_id, conversacion_id, descripcion, datos,
                        estado, asignado_a, creado_en, cerrado_en)
    SELECT conv.usuario_id, conv.servicio_id, a.id, conv.id,
           'No hay conexión a la red en el laboratorio.',
           '{"tipo_falla": "red", "ubicacion": "Laboratorio de prueba", "equipo": "PC 12"}'::jsonb,
           'concluida', p.id, now() - interval '2 days', now() - interval '1 day'
    FROM conv, area a, usuario p
    WHERE a.clave = 'redes' AND p.google_sub = 'prueba-redes'
    RETURNING id, asignado_a
), h AS (
    INSERT INTO historial_estado (ticket_id, estado_anterior, estado_nuevo, usuario_id, nota, creado_en)
    SELECT t.id, x.anterior::estado_ticket, x.nuevo::estado_ticket,
           CASE WHEN x.por_personal THEN t.asignado_a END, x.nota, now() - x.hace
    FROM t
    CROSS JOIN (VALUES
        (NULL,          'recibida',    false, 'Solicitud generada por el asistente', interval '2 days'),
        ('recibida',    'en_revision', true,  NULL,                                  interval '47 hours'),
        ('en_revision', 'en_proceso',  true,  'Se revisa el switch del laboratorio', interval '40 hours'),
        ('en_proceso',  'concluida',   true,  'Se reemplazó el cable de red',        interval '1 day')
    ) AS x (anterior, nuevo, por_personal, nota, hace)
)
INSERT INTO comentario (ticket_id, autor_id, texto, creado_en)
SELECT t.id, t.asignado_a, 'Ya quedó la conexión, por favor confirma que funciona.', now() - interval '1 day'
FROM t;

COMMIT;

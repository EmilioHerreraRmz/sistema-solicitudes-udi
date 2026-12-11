-- =====================================================================
-- Sistema Inteligente para la Gestión de Solicitudes de la UDI - ESCOM
-- Trabajo Terminal 27-1-0015
-- Esquema de base de datos (PostgreSQL 16)
--
-- Corresponde a la sección "Diccionario de datos" del documento de
-- requerimientos. Los cambios al modelo deben reflejarse en ambos lados.
-- =====================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- ---------------------------------------------------------------------
-- Tipos enumerados
-- ---------------------------------------------------------------------

CREATE TYPE rol_usuario AS ENUM ('solicitante', 'personal', 'administrador');

CREATE TYPE estado_ticket AS ENUM (
    'recibida',
    'en_revision',
    'en_proceso',
    'concluida',
    'cancelada'
);

-- ---------------------------------------------------------------------
-- Usuarios y áreas
-- ---------------------------------------------------------------------

CREATE TABLE area (
    id      serial      PRIMARY KEY,
    clave   varchar(30) NOT NULL UNIQUE,
    nombre  varchar(80) NOT NULL
);

CREATE TABLE usuario (
    id               serial       PRIMARY KEY,
    google_sub       varchar(64)  UNIQUE,          -- nulo: pre-registrado, aún no inicia sesión
    -- Correo de acceso (cuenta de Google): institucional o personal. Recibe las notificaciones.
    correo           varchar(120) NOT NULL UNIQUE,
    nombre           varchar(150) NOT NULL,
    boleta_empleado  varchar(20)  UNIQUE,          -- nulo hasta completar el perfil
    telefono         varchar(15),                  -- nulo hasta completar el perfil
    -- Quien entra con cuenta personal declara su correo institucional en el perfil
    correo_institucional      varchar(120) UNIQUE,
    sin_correo_institucional  boolean      NOT NULL DEFAULT false,  -- p. ej. nuevo ingreso
    -- Se llena cuando la persona entra con la cuenta institucional que declaró (identidad verificada)
    google_sub_institucional  varchar(64)  UNIQUE,
    rol              rol_usuario  NOT NULL DEFAULT 'solicitante',
    activo           boolean      NOT NULL DEFAULT true,
    creado_en        timestamptz  NOT NULL DEFAULT now(),
    -- Versión del aviso de privacidad que la persona leyó (RNF-02); si cambia, se le vuelve a mostrar
    aviso_privacidad_version     varchar(20),
    aviso_privacidad_aceptado_en timestamptz,

    CONSTRAINT ck_usuario_correo_institucional
        CHECK (correo_institucional IS NULL OR correo_institucional ~* '^[^@\s]+@(alumno\.)?ipn\.mx$'),
    -- Teléfono mexicano a 10 dígitos
    CONSTRAINT ck_usuario_telefono
        CHECK (telefono IS NULL OR telefono ~ '^[0-9]{10}$')
);

CREATE TABLE usuario_area (
    usuario_id  integer NOT NULL REFERENCES usuario (id) ON DELETE CASCADE,
    area_id     integer NOT NULL REFERENCES area (id)    ON DELETE CASCADE,
    PRIMARY KEY (usuario_id, area_id)
);

-- ---------------------------------------------------------------------
-- Base de conocimiento (configurable desde RF-12)
-- ---------------------------------------------------------------------

CREATE TABLE servicio (
    id           serial       PRIMARY KEY,
    clave        varchar(30)  NOT NULL UNIQUE,   -- etiqueta del clasificador de intención
    nombre       varchar(100) NOT NULL,
    descripcion  text         NOT NULL,
    area_id      integer      REFERENCES area (id), -- nulo: el área la define un campo opcion
    activo       boolean      NOT NULL DEFAULT true,
    -- Si quien entra con cuenta personal (sin verificar) puede solicitarlo
    permite_cuenta_personal  boolean NOT NULL DEFAULT false
);

CREATE TABLE campo_servicio (
    id           serial       PRIMARY KEY,
    servicio_id  integer      NOT NULL REFERENCES servicio (id) ON DELETE CASCADE,
    clave        varchar(40)  NOT NULL,          -- llave dentro de ticket.datos
    etiqueta     varchar(100) NOT NULL,
    tipo         varchar(20)  NOT NULL,
    obligatorio  boolean      NOT NULL DEFAULT true,
    -- Para tipo opcion: [{"valor": "...", "etiqueta": "...", "area": "<clave de area>"?}]
    opciones     jsonb,
    pregunta     text         NOT NULL,          -- pregunta base del asistente
    orden        smallint     NOT NULL,
    -- Se llena con un dato del perfil cuando se conoce, y entonces no se pregunta
    autollenado  varchar(30),

    CONSTRAINT uq_campo_servicio_clave UNIQUE (servicio_id, clave),
    CONSTRAINT ck_campo_tipo
        CHECK (tipo IN ('texto', 'numero', 'fecha', 'hora', 'opcion')),
    CONSTRAINT ck_campo_opciones
        CHECK ((tipo = 'opcion') = (opciones IS NOT NULL)),
    CONSTRAINT ck_campo_opciones_arreglo
        CHECK (opciones IS NULL OR jsonb_typeof(opciones) = 'array'),
    CONSTRAINT ck_campo_autollenado
        CHECK (autollenado IS NULL OR autollenado IN ('correo_contacto', 'correo_institucional'))
);

CREATE TABLE requisito_evidencia (
    id             serial       PRIMARY KEY,
    servicio_id    integer      NOT NULL REFERENCES servicio (id) ON DELETE CASCADE,
    nombre         varchar(100) NOT NULL,
    formatos       text[]       NOT NULL,
    tamano_max_mb  smallint     NOT NULL DEFAULT 5,
    obligatorio    boolean      NOT NULL DEFAULT true,

    CONSTRAINT ck_requisito_formatos
        CHECK (cardinality(formatos) > 0 AND formatos <@ ARRAY['pdf', 'jpg', 'png']),
    CONSTRAINT ck_requisito_tamano
        CHECK (tamano_max_mb BETWEEN 1 AND 10)
);

CREATE TABLE articulo_conocimiento (
    id              serial       PRIMARY KEY,
    servicio_id     integer      REFERENCES servicio (id) ON DELETE SET NULL, -- nulo: general
    titulo          varchar(150) NOT NULL,
    contenido       text         NOT NULL,
    activo          boolean      NOT NULL DEFAULT true,
    actualizado_en  timestamptz  NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- Conversación e IA
-- ---------------------------------------------------------------------

CREATE TABLE conversacion (
    id           serial      PRIMARY KEY,
    usuario_id   integer     NOT NULL REFERENCES usuario (id),
    servicio_id  integer     REFERENCES servicio (id),   -- nulo mientras no se identifica
    estado       varchar(20) NOT NULL DEFAULT 'activa',
    -- Avance de la solicitud: servicio, datos recopilados, descripción y si espera confirmación
    borrador     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    iniciada_en  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT ck_conversacion_estado
        CHECK (estado IN ('activa', 'ticket_generado', 'fuera_alcance', 'abandonada'))
);

CREATE TABLE mensaje (
    id               serial       PRIMARY KEY,
    conversacion_id  integer      NOT NULL REFERENCES conversacion (id) ON DELETE CASCADE,
    emisor           varchar(10)  NOT NULL,
    contenido        text         NOT NULL,
    intencion        varchar(30),               -- predicción del clasificador
    confianza        numeric(4,3),              -- probabilidad de la predicción
    creado_en        timestamptz  NOT NULL DEFAULT now(),

    CONSTRAINT ck_mensaje_emisor
        CHECK (emisor IN ('usuario', 'asistente')),
    CONSTRAINT ck_mensaje_confianza
        CHECK (confianza IS NULL OR confianza BETWEEN 0 AND 1),
    -- Solo los mensajes del usuario pasan por el clasificador
    CONSTRAINT ck_mensaje_intencion_usuario
        CHECK (emisor = 'usuario' OR (intencion IS NULL AND confianza IS NULL))
);

CREATE TABLE ejemplo_entrenamiento (
    id           serial      PRIMARY KEY,
    texto        text        NOT NULL,
    servicio_id  integer     REFERENCES servicio (id),  -- nulo: fuera de alcance
    origen       varchar(15) NOT NULL,
    conjunto     varchar(15) NOT NULL,

    CONSTRAINT ck_ejemplo_origen
        CHECK (origen IN ('sintetico', 'correo_udi', 'encuesta', 'entrevista', 'manual')),
    CONSTRAINT ck_ejemplo_conjunto
        CHECK (conjunto IN ('entrenamiento', 'prueba'))
);

-- ---------------------------------------------------------------------
-- Tickets
-- ---------------------------------------------------------------------

-- Consecutivo del folio TKT-AAAA-NNNN
CREATE SEQUENCE ticket_folio_seq;

CREATE TABLE ticket (
    id               serial        PRIMARY KEY,
    folio            varchar(20)   NOT NULL UNIQUE DEFAULT (
                         'TKT-' || to_char(now(), 'YYYY') || '-' ||
                         lpad(nextval('ticket_folio_seq')::text, 4, '0')
                     ),
    solicitante_id   integer       NOT NULL REFERENCES usuario (id),
    servicio_id      integer       NOT NULL REFERENCES servicio (id),
    area_id          integer       NOT NULL REFERENCES area (id),
    conversacion_id  integer       UNIQUE REFERENCES conversacion (id),
    descripcion      text          NOT NULL,
    datos            jsonb         NOT NULL DEFAULT '{}'::jsonb,
    estado           estado_ticket NOT NULL DEFAULT 'recibida',
    asignado_a       integer       REFERENCES usuario (id),
    creado_en        timestamptz   NOT NULL DEFAULT now(),
    cerrado_en       timestamptz,

    CONSTRAINT ck_ticket_datos_objeto
        CHECK (jsonb_typeof(datos) = 'object'),
    -- cerrado_en se llena solo en los estados finales
    CONSTRAINT ck_ticket_cierre
        CHECK ((estado IN ('concluida', 'cancelada')) = (cerrado_en IS NOT NULL))
);

CREATE TABLE evidencia (
    id               serial       PRIMARY KEY,
    conversacion_id  integer      NOT NULL REFERENCES conversacion (id),
    ticket_id        integer      REFERENCES ticket (id),           -- se llena al confirmar
    requisito_id     integer      REFERENCES requisito_evidencia (id) ON DELETE SET NULL,
    nombre_archivo   varchar(255) NOT NULL,
    ruta             varchar(255) NOT NULL UNIQUE,
    tipo_mime        varchar(50)  NOT NULL,
    tamano_bytes     integer      NOT NULL,
    subido_en        timestamptz  NOT NULL DEFAULT now(),

    CONSTRAINT ck_evidencia_mime
        CHECK (tipo_mime IN ('application/pdf', 'image/jpeg', 'image/png')),
    -- Tope absoluto de 10 MB; el límite por servicio está en requisito_evidencia
    CONSTRAINT ck_evidencia_tamano
        CHECK (tamano_bytes > 0 AND tamano_bytes <= 10 * 1024 * 1024)
);

CREATE TABLE historial_estado (
    id               serial        PRIMARY KEY,
    ticket_id        integer       NOT NULL REFERENCES ticket (id) ON DELETE CASCADE,
    estado_anterior  estado_ticket,                 -- nulo en el registro inicial
    estado_nuevo     estado_ticket NOT NULL,
    usuario_id       integer       REFERENCES usuario (id), -- nulo: cambio del sistema
    nota             text,
    creado_en        timestamptz   NOT NULL DEFAULT now()
);

CREATE TABLE comentario (
    id         serial      PRIMARY KEY,
    ticket_id  integer     NOT NULL REFERENCES ticket (id) ON DELETE CASCADE,
    autor_id   integer     NOT NULL REFERENCES usuario (id),
    texto      text        NOT NULL,
    creado_en  timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- Índices para las consultas frecuentes
-- ---------------------------------------------------------------------

CREATE INDEX ix_ticket_area_estado      ON ticket (area_id, estado);      -- RF-10 bandeja
CREATE INDEX ix_ticket_solicitante      ON ticket (solicitante_id);       -- RF-09
CREATE INDEX ix_ticket_asignado         ON ticket (asignado_a);
CREATE INDEX ix_conversacion_usuario    ON conversacion (usuario_id);
CREATE INDEX ix_mensaje_conversacion    ON mensaje (conversacion_id, creado_en);
CREATE INDEX ix_evidencia_conversacion  ON evidencia (conversacion_id);
CREATE INDEX ix_evidencia_ticket        ON evidencia (ticket_id);
CREATE INDEX ix_historial_ticket        ON historial_estado (ticket_id, creado_en);
CREATE INDEX ix_comentario_ticket       ON comentario (ticket_id, creado_en);
CREATE INDEX ix_ejemplo_conjunto        ON ejemplo_entrenamiento (conjunto, servicio_id);

COMMIT;

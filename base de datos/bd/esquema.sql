-- =============================================================
-- Proyecto Python SGE · Bloque A · esquema.sql
-- Base de datos SQLite para el control del material de prácticas
-- 10 tablas: catálogo, plantillas y sesiones
-- =============================================================

PRAGMA foreign_keys = ON;

-- -------------------------------------------------------------
-- CATÁLOGO
-- -------------------------------------------------------------

CREATE TABLE IF NOT EXISTS titulacion (
    id_titulacion     INTEGER PRIMARY KEY,
    nombre_titulacion VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS modulo (
    id_modulo     INTEGER PRIMARY KEY,
    nombre_modulo VARCHAR(100) NOT NULL,
    id_titulacion INTEGER NOT NULL,
    CONSTRAINT uq_modulo_nombre_titulacion UNIQUE (nombre_modulo, id_titulacion),
    FOREIGN KEY (id_titulacion) REFERENCES titulacion (id_titulacion) ON DELETE RESTRICT
);

-- Propuesta aprobada por Johan: grupo con su curso y turno
CREATE TABLE IF NOT EXISTS grupo (
    id_grupo      INTEGER PRIMARY KEY,
    codigo_grupo  VARCHAR(20) NOT NULL UNIQUE,
    curso         VARCHAR(20) NOT NULL,
    turno         VARCHAR(20) NOT NULL,
    id_titulacion INTEGER NOT NULL,
    CONSTRAINT ck_grupo_turno CHECK (turno IN ('diurno', 'vespertino')),
    FOREIGN KEY (id_titulacion) REFERENCES titulacion (id_titulacion) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS espacio (
    id_espacio        INTEGER PRIMARY KEY,
    nombre_espacio    VARCHAR(45) NOT NULL UNIQUE,
    equipamiento_fijo TEXT,
    comprueba_solape  INTEGER NOT NULL DEFAULT 1,
    CONSTRAINT ck_espacio_comprueba_solape CHECK (comprueba_solape IN (0, 1))
);

CREATE TABLE IF NOT EXISTS categoria (
    id_categoria     INTEGER PRIMARY KEY,
    nombre_categoria VARCHAR(45) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS material (
    id_material     INTEGER PRIMARY KEY,
    nombre_material VARCHAR(45) NOT NULL UNIQUE,
    stock_total     INTEGER NOT NULL,
    en_reparacion   INTEGER NOT NULL DEFAULT 0,
    es_consumible   INTEGER NOT NULL DEFAULT 0,
    id_categoria    INTEGER NOT NULL,
    CONSTRAINT ck_material_stock      CHECK (stock_total >= 0),
    CONSTRAINT ck_material_reparacion CHECK (en_reparacion BETWEEN 0 AND stock_total),
    CONSTRAINT ck_material_consumible CHECK (es_consumible IN (0, 1)),
    FOREIGN KEY (id_categoria) REFERENCES categoria (id_categoria) ON DELETE RESTRICT
);

-- -------------------------------------------------------------
-- PLANTILLAS (las hojas de práctica que se repiten cada curso)
-- -------------------------------------------------------------

CREATE TABLE IF NOT EXISTS plantilla_practica (
    id_plantilla_P     INTEGER PRIMARY KEY,
    codigo_plantilla_P VARCHAR(20) NOT NULL UNIQUE,
    nombre_plantilla_P VARCHAR(45),
    tipo               VARCHAR(20) NOT NULL DEFAULT 'clase',
    id_modulo          INTEGER,            -- admite NULL: muchas hojas solo indican el área
    CONSTRAINT ck_plantilla_tipo CHECK (tipo IN ('clase', 'examen', 'repaso', 'evento')),
    FOREIGN KEY (id_modulo) REFERENCES modulo (id_modulo) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS plantilla_material (
    id_plantilla_P INTEGER NOT NULL,
    id_material    INTEGER NOT NULL,
    cantidad       INTEGER NOT NULL,
    nota           TEXT,                   -- alternativas o unidad concreta
    PRIMARY KEY (id_plantilla_P, id_material),
    CONSTRAINT ck_plantilla_material_cantidad CHECK (cantidad > 0),
    FOREIGN KEY (id_plantilla_P) REFERENCES plantilla_practica (id_plantilla_P) ON DELETE CASCADE,
    FOREIGN KEY (id_material)    REFERENCES material (id_material) ON DELETE RESTRICT
);

-- -------------------------------------------------------------
-- SESIONES (cada práctica con fecha, hora, espacio y grupo)
-- -------------------------------------------------------------

CREATE TABLE IF NOT EXISTS sesion (
    id_sesion          INTEGER PRIMARY KEY,
    fecha_sesion       TEXT NOT NULL,      -- 'AAAA-MM-DD'
    hora_inicio_sesion TEXT NOT NULL,      -- 'HH:MM'
    hora_fin_sesion    TEXT NOT NULL,      -- 'HH:MM'
    profesor           VARCHAR(150) NOT NULL,
    estado             VARCHAR(20) NOT NULL DEFAULT 'borrador',
    num_equipos        INTEGER NOT NULL DEFAULT 1,
    id_plantilla_P     INTEGER NOT NULL,
    id_espacio         INTEGER NOT NULL,
    id_grupo           INTEGER NOT NULL,
    CONSTRAINT ck_sesion_fecha       CHECK (fecha_sesion GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'),
    CONSTRAINT ck_sesion_formato_hora CHECK (hora_inicio_sesion GLOB '[0-2][0-9]:[0-5][0-9]'
                                         AND hora_fin_sesion    GLOB '[0-2][0-9]:[0-5][0-9]'),
    CONSTRAINT ck_sesion_horas       CHECK (hora_inicio_sesion < hora_fin_sesion),
    CONSTRAINT ck_sesion_estado      CHECK (estado IN ('borrador', 'pendiente', 'confirmada', 'cancelada')),
    CONSTRAINT ck_sesion_num_equipos CHECK (num_equipos > 0),
    FOREIGN KEY (id_plantilla_P) REFERENCES plantilla_practica (id_plantilla_P) ON DELETE RESTRICT,
    FOREIGN KEY (id_espacio)     REFERENCES espacio (id_espacio) ON DELETE RESTRICT,
    FOREIGN KEY (id_grupo)       REFERENCES grupo (id_grupo) ON DELETE RESTRICT
);

-- Cantidad ya multiplicada por num_equipos al copiar la plantilla
CREATE TABLE IF NOT EXISTS sesion_material (
    id_sesion   INTEGER NOT NULL,
    id_material INTEGER NOT NULL,
    cantidad    INTEGER NOT NULL,
    PRIMARY KEY (id_sesion, id_material),
    CONSTRAINT ck_sesion_material_cantidad CHECK (cantidad > 0),
    FOREIGN KEY (id_sesion)   REFERENCES sesion (id_sesion) ON DELETE CASCADE,
    FOREIGN KEY (id_material) REFERENCES material (id_material) ON DELETE RESTRICT
);

-- -------------------------------------------------------------
-- ÍNDICES para la consulta de solapes
-- -------------------------------------------------------------

CREATE INDEX IF NOT EXISTS ix_sesion_fecha_espacio ON sesion (fecha_sesion, id_espacio);
CREATE INDEX IF NOT EXISTS ix_sesion_material_material ON sesion_material (id_material);

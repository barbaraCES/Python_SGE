PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS titulacion (
    id_titulacion     INTEGER PRIMARY KEY,
    nombre_titulacion VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS modulo (
    id_modulo     INTEGER PRIMARY KEY,
    nombre_modulo VARCHAR(100) NOT NULL,
    id_titulacion INTEGER NOT NULL,
    FOREIGN KEY  (id_titulacion) REFERENCES titulacion (id_titulacion) ON DELETE RESTRICT,
    CONSTRAINT uq_modulo_nombre_titulacion UNIQUE (nombre_modulo, id_titulacion)
);

-- Base de datos de Viajes Aventura (SQLite)
-- Se ejecuta automáticamente la primera vez que corre el programa.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuario (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre           TEXT    NOT NULL,
    rut              TEXT    NOT NULL UNIQUE,
    correo           TEXT    NOT NULL UNIQUE,
    clave_hash       TEXT    NOT NULL,              -- nunca la contraseña en texto plano
    rol              TEXT    NOT NULL CHECK (rol IN ('administrador', 'cliente')),
    intentos_fallidos INTEGER NOT NULL DEFAULT 0,
    bloqueado_hasta  TEXT                            -- fecha y hora ISO, o NULL
);

CREATE TABLE IF NOT EXISTS destino (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre       TEXT    NOT NULL,
    descripcion  TEXT    NOT NULL,
    actividades  TEXT    NOT NULL,
    costo        INTEGER NOT NULL CHECK (costo > 0),
    activo       INTEGER NOT NULL DEFAULT 1          -- 0 = eliminado (borrado lógico)
);

CREATE TABLE IF NOT EXISTS paquete (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre            TEXT    NOT NULL,
    fecha_inicio      TEXT    NOT NULL,
    fecha_termino     TEXT    NOT NULL,
    cupos_totales     INTEGER NOT NULL CHECK (cupos_totales > 0),
    cupos_disponibles INTEGER NOT NULL CHECK (cupos_disponibles >= 0),
    costo             INTEGER NOT NULL CHECK (costo > 0),  -- suma de los destinos
    activo            INTEGER NOT NULL DEFAULT 1,
    CHECK (fecha_termino > fecha_inicio),
    CHECK (cupos_disponibles <= cupos_totales)
);

-- Relación N:M entre paquete y destino
CREATE TABLE IF NOT EXISTS paquete_destino (
    paquete_id INTEGER NOT NULL REFERENCES paquete(id),
    destino_id INTEGER NOT NULL REFERENCES destino(id),
    PRIMARY KEY (paquete_id, destino_id)
);

CREATE TABLE IF NOT EXISTS reserva (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id  INTEGER NOT NULL REFERENCES usuario(id),
    paquete_id  INTEGER NOT NULL REFERENCES paquete(id),
    fecha       TEXT    NOT NULL,
    pasajeros   INTEGER NOT NULL CHECK (pasajeros > 0),
    monto_total INTEGER NOT NULL CHECK (monto_total > 0),
    estado      TEXT    NOT NULL DEFAULT 'vigente' CHECK (estado IN ('vigente', 'cancelada'))
);

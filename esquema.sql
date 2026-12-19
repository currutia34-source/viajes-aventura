-- =====================================================================
-- Base de datos de Viajes Aventura (SQLite) - versión 2 del esquema
-- Coincide con el modelo de datos y el modelo relacional del informe.
-- El programa la ejecuta solo, la primera vez que se abre (BaseDatos.inicializar).
-- =====================================================================

PRAGMA foreign_keys = ON;

-- Cuentas de clientes y del administrador (RF-10, RF-15, RNF-01, RNF-05)
CREATE TABLE IF NOT EXISTS usuarios (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre            TEXT    NOT NULL CHECK (length(trim(nombre)) >= 2),
    rut               TEXT    NOT NULL UNIQUE,      -- formato 12345678-5
    correo            TEXT    NOT NULL UNIQUE,      -- en minúsculas
    clave_hash        TEXT    NOT NULL,             -- hash bcrypt, nunca la contraseña
    perfil            TEXT    NOT NULL CHECK (perfil IN ('cliente', 'administrador')),
    intentos_fallidos INTEGER NOT NULL DEFAULT 0 CHECK (intentos_fallidos >= 0),
    bloqueo_hasta     TEXT                          -- fecha y hora ISO, o NULL
);

-- Destinos turísticos (RF-01 a RF-04)
CREATE TABLE IF NOT EXISTS destinos (
    codigo       INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre       TEXT    NOT NULL,
    descripcion  TEXT    NOT NULL,
    actividades  TEXT    NOT NULL,
    costo        INTEGER NOT NULL CHECK (costo > 0),      -- pesos chilenos
    activo       INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1))  -- 0 = eliminado
);

-- Paquetes turísticos (RF-05 a RF-09). El costo no se guarda: es la suma de
-- los destinos y se calcula cada vez (RF-07).
CREATE TABLE IF NOT EXISTS paquetes (
    codigo            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre            TEXT    NOT NULL,
    fecha_inicio      TEXT    NOT NULL,             -- AAAA-MM-DD
    fecha_termino     TEXT    NOT NULL,             -- AAAA-MM-DD
    cupos_disponibles INTEGER NOT NULL CHECK (cupos_disponibles >= 0),
    activo            INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    CHECK (fecha_termino > fecha_inicio)
);

-- Relación muchos a muchos: un paquete tiene 2 o más destinos y un destino
-- puede estar en muchos paquetes.
CREATE TABLE IF NOT EXISTS paquete_destino (
    paquete_codigo INTEGER NOT NULL REFERENCES paquetes (codigo),
    destino_codigo INTEGER NOT NULL REFERENCES destinos (codigo),
    PRIMARY KEY (paquete_codigo, destino_codigo)
);

-- Reservas de los clientes (RF-11 a RF-14)
CREATE TABLE IF NOT EXISTS reservas (
    codigo             INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id         INTEGER NOT NULL REFERENCES usuarios (id),
    paquete_codigo     INTEGER NOT NULL REFERENCES paquetes (codigo),
    fecha              TEXT    NOT NULL,            -- AAAA-MM-DD HH:MM:SS
    cantidad_pasajeros INTEGER NOT NULL CHECK (cantidad_pasajeros >= 1),
    monto_total        INTEGER NOT NULL CHECK (monto_total > 0),  -- no cambia después
    estado             TEXT    NOT NULL DEFAULT 'vigente'
                               CHECK (estado IN ('vigente', 'cancelada'))
);

-- Índices para las consultas más usadas (historial del cliente y reservas por paquete)
CREATE INDEX IF NOT EXISTS idx_reservas_cliente ON reservas (cliente_id);
CREATE INDEX IF NOT EXISTS idx_reservas_paquete ON reservas (paquete_codigo);
CREATE INDEX IF NOT EXISTS idx_paquete_destino_destino ON paquete_destino (destino_codigo);

-- Versión del esquema: el programa la revisa para detectar bases antiguas.
PRAGMA user_version = 2;

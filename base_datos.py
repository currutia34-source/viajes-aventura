"""Acceso a datos: única clase que habla con la base de datos (RNF-06, RNF-07).

- La configuración (ruta de la base, intentos, cuenta de administrador) se lee
  del archivo .env, que no se sube a GitHub (RNF-02).
- Todas las consultas son parametrizadas con "?" (RNF-03): los datos del
  usuario nunca se pegan dentro del texto SQL.
- Cada error de SQLite se traduce a un mensaje claro en español (RNF-08). El
  detalle técnico queda en errores.log y no se muestra al usuario.

Se usa SQLite: viene incluida en Python, guarda todo en un archivo local y no
necesita servidor ni conexión a internet.
"""
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from errores import (ErrorBaseDatos, ErrorConfiguracion, ErrorNegocio,
                     ErrorValidacion, registrar_error)
from modelos import Cliente, Destino, PaqueteTuristico, Reserva, Usuario

CARPETA = Path(__file__).resolve().parent
VERSION_ESQUEMA = 2
TABLAS = {"usuarios", "destinos", "paquetes", "paquete_destino", "reservas"}

MENSAJE_SIN_ACCESO = ("En este momento no podemos acceder al sistema. "
                      "Intenta de nuevo en unos minutos o avisa al administrador.")


class BaseDatos:
    """Guarda y recupera usuarios, destinos, paquetes y reservas."""

    def __init__(self, ruta=None, ruta_esquema=None, ruta_env=None, espera_segundos=5):
        self._espera = espera_segundos  # cuánto esperar si otro programa usa la base
        self._conexion = None          # conexión abierta durante una transacción
        self.avisos = []               # problemas de configuración para mostrar al iniciar
        self.configuracion = self._cargar_configuracion(ruta_env)
        self._ruta = str(ruta or self.configuracion["ruta_bd"])
        self._ruta_esquema = Path(ruta_esquema or CARPETA / "esquema.sql")

    # ================================================================ configuración
    def _cargar_configuracion(self, ruta_env=None):
        """Lee el .env. Si falta o tiene valores inválidos, usa valores seguros por defecto."""
        ruta_env = Path(ruta_env or CARPETA / ".env")
        if ruta_env.exists():
            try:
                from dotenv import load_dotenv
                load_dotenv(ruta_env)
            except Exception:  # archivo ilegible o con formato raro
                registrar_error("No se pudo leer el archivo .env")
                self.avisos.append("No se pudo leer el archivo .env; "
                                   "se usarán los valores por defecto.")
        else:
            self.avisos.append("No se encontró el archivo .env. Copia .env.example "
                               "como .env; mientras tanto se usan valores por defecto.")

        ruta_bd = os.getenv("RUTA_BD", "").strip() or "viajes_aventura.db"
        if not Path(ruta_bd).is_absolute():
            ruta_bd = str(CARPETA / ruta_bd)   # siempre junto al programa
        return {
            "ruta_bd": ruta_bd,
            "max_intentos": self._leer_entero("MAX_INTENTOS", 3, 1, 10),
            "minutos_bloqueo": self._leer_entero("MINUTOS_BLOQUEO", 5, 1, 1440),
            "admin_nombre": os.getenv("ADMIN_NOMBRE", "Administrador").strip(),
            "admin_rut": os.getenv("ADMIN_RUT", "11111111-1").strip(),
            "admin_correo": os.getenv("ADMIN_CORREO", "").strip(),
            "admin_clave": os.getenv("ADMIN_CLAVE", ""),
        }

    def _leer_entero(self, nombre, por_defecto, minimo, maximo):
        valor = os.getenv(nombre, "").strip()
        if not valor:
            return por_defecto
        try:
            numero = int(valor)
            if minimo <= numero <= maximo:
                return numero
        except ValueError:
            pass
        self.avisos.append(f"El valor de {nombre} en el .env no es válido; "
                           f"se usará {por_defecto}.")
        return por_defecto

    # ================================================================ conexión y errores
    @contextmanager
    def _transaccion(self):
        """Abre la base, ejecuta todo como una sola transacción y la cierra.

        Si algo falla en medio, se deshacen todos los cambios (rollback): por
        ejemplo, nunca queda una reserva guardada sin descontar sus cupos.
        """
        try:
            conexion = sqlite3.connect(self._ruta, timeout=self._espera)
        except sqlite3.Error as error:
            raise self._traducir_error(error) from None
        conexion.row_factory = sqlite3.Row
        self._conexion = conexion
        try:
            conexion.execute("PRAGMA foreign_keys = ON")
            yield conexion
            conexion.commit()
        except sqlite3.Error as error:
            self._deshacer(conexion)
            raise self._traducir_error(error) from None
        except BaseException:
            self._deshacer(conexion)
            raise
        finally:
            conexion.close()
            self._conexion = None

    @staticmethod
    def _deshacer(conexion):
        try:
            conexion.rollback()
        except sqlite3.Error:
            pass

    def _traducir_error(self, error):
        """Convierte un error técnico de SQLite en un mensaje claro para el usuario."""
        registrar_error(f"Error de base de datos ({self._ruta}): {error}")
        texto = str(error).lower()
        if isinstance(error, sqlite3.IntegrityError):
            mensaje = ("Los datos no cumplen las reglas de la base de datos "
                       "(por ejemplo, un dato repetido). No se guardó nada.")
        elif "locked" in texto or "busy" in texto:
            mensaje = ("La base de datos está ocupada por otro programa (por ejemplo, "
                       "DB Browser con cambios sin guardar). Cierra ese programa "
                       "e intenta de nuevo.")
        elif "unable to open" in texto:
            mensaje = (MENSAJE_SIN_ACCESO + " (No se pudo abrir el archivo de la base "
                       "de datos: revisa que la carpeta exista y que tengas permiso.)")
        elif "readonly" in texto or "read-only" in texto:
            mensaje = ("La base de datos está en modo solo lectura: no se pueden "
                       "guardar cambios. Revisa los permisos del archivo.")
        elif "not a database" in texto or "malformed" in texto or "corrupt" in texto:
            mensaje = ("El archivo de la base de datos está dañado o no es una base "
                       "de datos válida. Restaura una copia de respaldo o crea una nueva.")
        elif "disk" in texto and ("full" in texto or "i/o" in texto):
            mensaje = ("No se pudo escribir en el disco (puede estar lleno o con "
                       "fallas). Libera espacio e intenta de nuevo.")
        elif "no such table" in texto or "no such column" in texto:
            mensaje = ("La base de datos no tiene la estructura que espera el programa. "
                       "Crea una base nueva (ver README).")
        else:
            mensaje = MENSAJE_SIN_ACCESO
        return ErrorBaseDatos(mensaje)

    def _ejecutar_consulta(self, sql, parametros=()):
        """Ejecuta una consulta SELECT parametrizada y devuelve sus filas."""
        if self._conexion is not None:          # dentro de una transacción
            return self._conexion.execute(sql, parametros).fetchall()
        with self._transaccion() as conexion:
            return conexion.execute(sql, parametros).fetchall()

    def ejecutar_transaccion(self, operaciones):
        """Ejecuta varias sentencias como una sola transacción.

        Cada operación es (sql, parámetros, filas_mínimas, mensaje). Si una
        sentencia afecta menos filas de las esperadas (por ejemplo, otro cliente
        tomó los últimos cupos), se deshace todo y se informa el mensaje.
        Devuelve el último id insertado por cada sentencia.
        """
        ids = []
        with self._transaccion() as conexion:
            for sql, parametros, filas_minimas, mensaje in operaciones:
                cursor = conexion.execute(sql, parametros)
                if cursor.rowcount < filas_minimas:
                    raise ErrorNegocio(mensaje)
                ids.append(cursor.lastrowid)
        return ids

    # ================================================================ estructura
    def inicializar(self):
        """Crea las tablas la primera vez y revisa que la base sea de esta versión."""
        try:
            esquema = self._ruta_esquema.read_text(encoding="utf-8")
        except OSError:
            registrar_error("No se pudo leer esquema.sql")
            raise ErrorConfiguracion(
                "No se encontró el archivo esquema.sql junto al programa. "
                "Descarga de nuevo el proyecto completo.") from None
        carpeta = Path(self._ruta).parent
        if not carpeta.is_dir():
            raise ErrorBaseDatos(
                MENSAJE_SIN_ACCESO + f" (La carpeta {carpeta} no existe: revisa"
                " RUTA_BD en el .env.)")

        with self._transaccion() as conexion:
            version = conexion.execute("PRAGMA user_version").fetchone()[0]
            tablas = {fila[0] for fila in conexion.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
            tablas.discard("sqlite_sequence")
            if version == 0 and tablas:
                raise ErrorBaseDatos(
                    "La base de datos es de una versión anterior del programa. "
                    "Cámbiale el nombre al archivo (o bórralo) y vuelve a abrir el "
                    "programa para crear una base nueva.")
            if version > VERSION_ESQUEMA:
                raise ErrorBaseDatos(
                    "La base de datos es de una versión más nueva del programa. "
                    "Actualiza el programa desde GitHub.")
            if version == 0:
                conexion.executescript(esquema)
            elif not TABLAS <= tablas:
                raise ErrorBaseDatos(
                    "A la base de datos le faltan tablas. Restaura una copia de "
                    "respaldo o crea una base nueva (ver README).")

    # ================================================================ usuarios
    def existe_administrador(self):
        return bool(self._ejecutar_consulta(
            "SELECT 1 FROM usuarios WHERE perfil = 'administrador'"))

    def crear_administrador_inicial(self, usuario):
        """Crea la cuenta del administrador si todavía no existe ninguna (HU-15b)."""
        if self.existe_administrador():
            return False
        self.guardar_usuario(usuario)
        return True

    def guardar_usuario(self, usuario):
        """Inserta un usuario nuevo o actualiza sus intentos y bloqueo."""
        bloqueo = usuario.bloqueo_hasta.isoformat() if usuario.bloqueo_hasta else None
        if usuario.id is None:
            try:
                ids = self.ejecutar_transaccion([(
                    "INSERT INTO usuarios (nombre, rut, correo, clave_hash, perfil,"
                    " intentos_fallidos, bloqueo_hasta) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (usuario.nombre, usuario.rut, usuario.correo, usuario.clave_hash,
                     usuario.perfil, usuario.intentos_fallidos, bloqueo), 1, "")])
            except ErrorBaseDatos:
                if self.existe_correo_o_rut(usuario.correo, usuario.rut):
                    raise ErrorValidacion("Ya existe una cuenta con ese correo o RUT.") from None
                raise
            usuario.asignar_id(ids[0])
        else:
            self.ejecutar_transaccion([(
                "UPDATE usuarios SET intentos_fallidos = ?, bloqueo_hasta = ? WHERE id = ?",
                (usuario.intentos_fallidos, bloqueo, usuario.id), 1,
                "La cuenta ya no existe.")])

    def buscar_usuario_por_correo(self, correo):
        filas = self._ejecutar_consulta(
            "SELECT * FROM usuarios WHERE correo = ?", (correo,))
        if not filas:
            return None
        f = filas[0]
        try:
            bloqueo = datetime.fromisoformat(f["bloqueo_hasta"]) if f["bloqueo_hasta"] else None
        except ValueError:
            bloqueo = None
        return Usuario.crear(f["perfil"], f["id"], f["nombre"], f["rut"], f["correo"],
                             f["clave_hash"], f["intentos_fallidos"], bloqueo)

    def existe_correo_o_rut(self, correo, rut):
        return bool(self._ejecutar_consulta(
            "SELECT 1 FROM usuarios WHERE correo = ? OR rut = ?", (correo, rut)))

    # ================================================================ destinos
    def guardar_destino(self, destino):
        if destino.codigo is None:
            ids = self.ejecutar_transaccion([(
                "INSERT INTO destinos (nombre, descripcion, actividades, costo, activo)"
                " VALUES (?, ?, ?, ?, ?)",
                (destino.nombre, destino.descripcion, destino.actividades,
                 destino.costo, int(destino.activo)), 1, "")])
            destino.asignar_codigo(ids[0])
        else:
            self.ejecutar_transaccion([(
                "UPDATE destinos SET nombre = ?, descripcion = ?, actividades = ?,"
                " costo = ?, activo = ? WHERE codigo = ?",
                (destino.nombre, destino.descripcion, destino.actividades,
                 destino.costo, int(destino.activo), destino.codigo), 1,
                f"No existe el destino con código {destino.codigo}.")])

    def listar_destinos(self, codigo=None):
        """Destinos activos (o uno solo), con los paquetes con reservas vigentes que lo usan."""
        sql = "SELECT * FROM destinos WHERE activo = 1"
        parametros = ()
        if codigo is not None:
            sql += " AND codigo = ?"
            parametros = (codigo,)
        destinos = []
        with self._transaccion():
            for f in self._ejecutar_consulta(sql + " ORDER BY codigo", parametros):
                paquetes = self._ejecutar_consulta(
                    "SELECT DISTINCT p.nombre FROM paquetes p"
                    " JOIN paquete_destino pd ON pd.paquete_codigo = p.codigo"
                    " JOIN reservas r ON r.paquete_codigo = p.codigo"
                    " WHERE pd.destino_codigo = ? AND r.estado = 'vigente'",
                    (f["codigo"],))
                destinos.append(Destino(f["codigo"], f["nombre"], f["descripcion"],
                                        f["actividades"], f["costo"], bool(f["activo"]),
                                        [p["nombre"] for p in paquetes]))
        return destinos

    def buscar_destino(self, codigo):
        encontrados = self.listar_destinos(codigo)
        return encontrados[0] if encontrados else None

    # ================================================================ paquetes
    def guardar_paquete(self, paquete):
        """Guarda el paquete y sus destinos en una sola transacción."""
        datos = (paquete.nombre, paquete.fecha_inicio.isoformat(),
                 paquete.fecha_termino.isoformat(), paquete.cupos_disponibles,
                 int(paquete.activo))
        with self._transaccion() as conexion:
            if paquete.codigo is None:
                cursor = conexion.execute(
                    "INSERT INTO paquetes (nombre, fecha_inicio, fecha_termino,"
                    " cupos_disponibles, activo) VALUES (?, ?, ?, ?, ?)", datos)
                paquete.asignar_codigo(cursor.lastrowid)
            else:
                cursor = conexion.execute(
                    "UPDATE paquetes SET nombre = ?, fecha_inicio = ?, fecha_termino = ?,"
                    " cupos_disponibles = ?, activo = ? WHERE codigo = ?",
                    (*datos, paquete.codigo))
                if cursor.rowcount == 0:
                    raise ErrorNegocio(f"No existe el paquete con código {paquete.codigo}.")
                conexion.execute("DELETE FROM paquete_destino WHERE paquete_codigo = ?",
                                 (paquete.codigo,))
            conexion.executemany(
                "INSERT INTO paquete_destino (paquete_codigo, destino_codigo) VALUES (?, ?)",
                [(paquete.codigo, d.codigo) for d in paquete.destinos])

    def listar_paquetes(self, codigo=None):
        """Paquetes activos (o uno solo) con sus destinos y su número de reservas vigentes."""
        sql = "SELECT * FROM paquetes WHERE activo = 1"
        parametros = ()
        if codigo is not None:
            sql += " AND codigo = ?"
            parametros = (codigo,)
        paquetes = []
        with self._transaccion():
            for f in self._ejecutar_consulta(sql + " ORDER BY fecha_inicio, codigo", parametros):
                destinos = [Destino(d["codigo"], d["nombre"], d["descripcion"],
                                    d["actividades"], d["costo"], bool(d["activo"]))
                            for d in self._ejecutar_consulta(
                                "SELECT d.* FROM destinos d"
                                " JOIN paquete_destino pd ON pd.destino_codigo = d.codigo"
                                " WHERE pd.paquete_codigo = ? ORDER BY d.codigo",
                                (f["codigo"],))]
                vigentes = self._ejecutar_consulta(
                    "SELECT COUNT(*) FROM reservas WHERE paquete_codigo = ?"
                    " AND estado = 'vigente'", (f["codigo"],))[0][0]
                paquetes.append(PaqueteTuristico(
                    f["codigo"], f["nombre"], self._fecha(f["fecha_inicio"]),
                    self._fecha(f["fecha_termino"]), f["cupos_disponibles"],
                    destinos, bool(f["activo"]), vigentes))
        return paquetes

    def buscar_paquete(self, codigo):
        encontrados = self.listar_paquetes(codigo)
        return encontrados[0] if encontrados else None

    # ================================================================ reservas
    def guardar_reserva(self, reserva):
        """Reserva nueva: descuenta cupos y la guarda. Reserva cancelada: devuelve cupos.

        Las dos sentencias van en la misma transacción, y el UPDATE revisa los
        cupos en la misma instrucción, para que nunca se vendan más cupos de los
        que hay aunque dos personas reserven al mismo tiempo.
        """
        n = reserva.cantidad_pasajeros
        codigo_paquete = reserva.paquete.codigo
        if reserva.codigo is None:
            ids = self.ejecutar_transaccion([
                ("UPDATE paquetes SET cupos_disponibles = cupos_disponibles - ?"
                 " WHERE codigo = ? AND activo = 1 AND cupos_disponibles >= ?",
                 (n, codigo_paquete, n), 1,
                 "Los cupos cambiaron mientras reservabas y ya no alcanzan. "
                 "No se guardó la reserva."),
                ("INSERT INTO reservas (cliente_id, paquete_codigo, fecha,"
                 " cantidad_pasajeros, monto_total, estado) VALUES (?, ?, ?, ?, ?, ?)",
                 (reserva.cliente.id, codigo_paquete,
                  reserva.fecha.isoformat(sep=" ", timespec="seconds"),
                  n, reserva.monto_total, reserva.estado), 1, ""),
            ])
            reserva.asignar_codigo(ids[1])
        else:
            self.ejecutar_transaccion([
                ("UPDATE reservas SET estado = ? WHERE codigo = ? AND estado = 'vigente'",
                 (reserva.estado, reserva.codigo), 1, "Esa reserva ya estaba cancelada."),
                ("UPDATE paquetes SET cupos_disponibles = cupos_disponibles + ?"
                 " WHERE codigo = ?", (n, codigo_paquete), 1,
                 "No se encontró el paquete de la reserva."),
            ])

    def listar_reservas(self, cliente_id=None, codigo=None):
        """Todas las reservas, o solo las de un cliente (RNF-04)."""
        sql = ("SELECT r.*, u.nombre AS u_nombre, u.rut AS u_rut, u.correo AS u_correo,"
               " p.nombre AS p_nombre, p.fecha_inicio, p.fecha_termino,"
               " p.cupos_disponibles, p.activo AS p_activo"
               " FROM reservas r"
               " JOIN usuarios u ON u.id = r.cliente_id"
               " JOIN paquetes p ON p.codigo = r.paquete_codigo WHERE 1 = 1")
        parametros = []
        if cliente_id is not None:
            sql += " AND r.cliente_id = ?"
            parametros.append(cliente_id)
        if codigo is not None:
            sql += " AND r.codigo = ?"
            parametros.append(codigo)
        reservas = []
        for f in self._ejecutar_consulta(sql + " ORDER BY r.codigo", tuple(parametros)):
            cliente = Cliente(f["cliente_id"], f["u_nombre"], f["u_rut"], f["u_correo"])
            paquete = PaqueteTuristico(f["paquete_codigo"], f["p_nombre"],
                                       self._fecha(f["fecha_inicio"]),
                                       self._fecha(f["fecha_termino"]),
                                       f["cupos_disponibles"], activo=bool(f["p_activo"]))
            reservas.append(Reserva(f["codigo"], cliente, paquete,
                                    self._fecha_hora(f["fecha"]), f["cantidad_pasajeros"],
                                    f["monto_total"], f["estado"]))
        return reservas

    def buscar_reserva(self, codigo, cliente_id):
        encontradas = self.listar_reservas(cliente_id, codigo)
        return encontradas[0] if encontradas else None

    # ================================================================ conversión de fechas
    @staticmethod
    def _fecha(texto):
        try:
            return date.fromisoformat(texto)
        except (TypeError, ValueError):
            registrar_error(f"Fecha inválida guardada en la base: {texto!r}")
            raise ErrorBaseDatos("Hay una fecha con formato inválido en la base de datos "
                                 "(¿se editó a mano?). Debe ser AAAA-MM-DD.") from None

    @staticmethod
    def _fecha_hora(texto):
        try:
            return datetime.fromisoformat(texto)
        except (TypeError, ValueError):
            registrar_error(f"Fecha y hora inválida guardada en la base: {texto!r}")
            raise ErrorBaseDatos("Hay una fecha con formato inválido en la base de datos "
                                 "(¿se editó a mano?). Debe ser AAAA-MM-DD HH:MM:SS.") from None

"""Reglas del negocio y consultas a la base de datos.

Todas las consultas usan parámetros (?) y nunca concatenan texto, para evitar
inyección SQL (RNF-03 / VA-28). Cada método revisa el perfil del usuario (HU-16).
"""
from datetime import date

import validaciones as v
from modelos import Destino, PaqueteTuristico, Reserva


class ErrorNegocio(Exception):
    """La acción no se puede hacer (sin permiso, sin cupos, etc.)."""


def exigir_admin(usuario):
    if not usuario.es_administrador():
        raise ErrorNegocio("No tienes permiso para esta acción.")


def exigir_cliente(usuario):
    if usuario.es_administrador():
        raise ErrorNegocio("Esta acción es solo para clientes.")


# ---------------------------------------------------------------- Destinos
class Destinos:
    def __init__(self, conexion):
        self.conexion = conexion

    def registrar(self, usuario, nombre, descripcion, actividades, costo):
        """HU-01 Registrar destino."""
        exigir_admin(usuario)
        datos = self._validar(nombre, descripcion, actividades, costo)
        with self.conexion.abrir() as bd:
            cursor = bd.execute(
                "INSERT INTO destino (nombre, descripcion, actividades, costo) VALUES (?, ?, ?, ?)",
                datos,
            )
            return cursor.lastrowid

    def listar(self):
        """HU-04 Ver lista de destinos (solo los activos)."""
        with self.conexion.abrir() as bd:
            filas = bd.execute(
                "SELECT id, nombre, descripcion, actividades, costo FROM destino WHERE activo = 1 ORDER BY id"
            ).fetchall()
        return [Destino(*fila) for fila in filas]

    def buscar(self, id_destino):
        with self.conexion.abrir() as bd:
            fila = bd.execute(
                "SELECT id, nombre, descripcion, actividades, costo FROM destino WHERE id = ? AND activo = 1",
                (id_destino,),
            ).fetchone()
        if fila is None:
            raise ErrorNegocio(f"No existe el destino con código {id_destino}.")
        return Destino(*fila)

    def modificar(self, usuario, id_destino, nombre, descripcion, actividades, costo):
        """HU-02 Modificar destino, elegido por su código."""
        exigir_admin(usuario)
        self.buscar(id_destino)
        datos = self._validar(nombre, descripcion, actividades, costo)
        with self.conexion.abrir() as bd:
            bd.execute(
                "UPDATE destino SET nombre = ?, descripcion = ?, actividades = ?, costo = ? WHERE id = ?",
                (*datos, id_destino),
            )

    def eliminar(self, usuario, id_destino):
        """HU-03 Eliminar destino si no está en un paquete con reservas vigentes.

        Es un borrado lógico (activo = 0): deja de aparecer en listas y paquetes
        nuevos, pero no rompe los paquetes y reservas que ya lo usan.
        """
        exigir_admin(usuario)
        self.buscar(id_destino)
        with self.conexion.abrir() as bd:
            en_uso = bd.execute(
                """SELECT 1 FROM paquete_destino pd
                   JOIN reserva r ON r.paquete_id = pd.paquete_id
                   WHERE pd.destino_id = ? AND r.estado = 'vigente'""",
                (id_destino,),
            ).fetchone()
            if en_uso:
                raise ErrorNegocio("No se puede eliminar: está en un paquete con reservas vigentes.")
            bd.execute("UPDATE destino SET activo = 0 WHERE id = ?", (id_destino,))

    @staticmethod
    def _validar(nombre, descripcion, actividades, costo):
        return (
            v.texto(nombre, "El nombre"),
            v.texto(descripcion, "La descripción", maximo=300),
            v.texto(actividades, "Las actividades", maximo=300),
            v.entero_positivo(costo, "El costo"),
        )


# ---------------------------------------------------------------- Paquetes
class Paquetes:
    def __init__(self, conexion, destinos):
        self.conexion = conexion
        self.destinos = destinos

    def crear(self, usuario, nombre, ids_destinos, inicio, termino, cupos):
        """HU-05 Crear paquete + HU-06 fechas y cupos + HU-07 costo automático."""
        exigir_admin(usuario)
        nombre = v.texto(nombre, "El nombre")
        inicio, termino = v.fecha(inicio, "La fecha de inicio"), v.fecha(termino, "La fecha de término")
        v.rango_fechas(inicio, termino)
        cupos = v.entero_positivo(cupos, "Los cupos")
        if not ids_destinos:
            raise v.ErrorValidacion("El paquete debe tener al menos un destino.")
        destinos = [self.destinos.buscar(i) for i in set(ids_destinos)]
        costo = PaqueteTuristico.calcular_costo(destinos)

        with self.conexion.abrir() as bd:
            cursor = bd.execute(
                """INSERT INTO paquete (nombre, fecha_inicio, fecha_termino, cupos_totales,
                                        cupos_disponibles, costo)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (nombre, inicio.isoformat(), termino.isoformat(), cupos, cupos, costo),
            )
            id_paquete = cursor.lastrowid
            for destino in destinos:
                bd.execute(
                    "INSERT INTO paquete_destino (paquete_id, destino_id) VALUES (?, ?)",
                    (id_paquete, destino.id),
                )
        return id_paquete

    def listar(self, solo_disponibles=False):
        """Todos los paquetes activos, o solo los disponibles para el cliente (HU-08):
        fecha de inicio futura y con cupos libres."""
        sql = "SELECT * FROM paquete WHERE activo = 1"
        parametros = ()
        if solo_disponibles:
            sql += " AND fecha_inicio > ? AND cupos_disponibles > 0"
            parametros = (date.today().isoformat(),)
        with self.conexion.abrir() as bd:
            filas = bd.execute(sql + " ORDER BY fecha_inicio", parametros).fetchall()
            paquetes = []
            for f in filas:
                nombres = bd.execute(
                    """SELECT d.nombre FROM destino d
                       JOIN paquete_destino pd ON pd.destino_id = d.id
                       WHERE pd.paquete_id = ?""",
                    (f["id"],),
                ).fetchall()
                paquetes.append(PaqueteTuristico(
                    f["id"], f["nombre"], date.fromisoformat(f["fecha_inicio"]),
                    date.fromisoformat(f["fecha_termino"]), f["cupos_totales"],
                    f["cupos_disponibles"], f["costo"], [n["nombre"] for n in nombres],
                ))
        return paquetes

    def modificar(self, usuario, id_paquete, nombre, inicio, termino, cupos_totales):
        """HU-09 Modificar paquete (nombre, fechas y cupos)."""
        exigir_admin(usuario)
        nombre = v.texto(nombre, "El nombre")
        inicio, termino = v.fecha(inicio, "La fecha de inicio"), v.fecha(termino, "La fecha de término")
        v.rango_fechas(inicio, termino)
        cupos_totales = v.entero_positivo(cupos_totales, "Los cupos")
        with self.conexion.abrir() as bd:
            fila = self._buscar(bd, id_paquete)
            reservados = fila["cupos_totales"] - fila["cupos_disponibles"]
            if cupos_totales < reservados:
                raise ErrorNegocio(f"Ya hay {reservados} cupos reservados; no puedes dejar menos.")
            bd.execute(
                """UPDATE paquete SET nombre = ?, fecha_inicio = ?, fecha_termino = ?,
                          cupos_totales = ?, cupos_disponibles = ? WHERE id = ?""",
                (nombre, inicio.isoformat(), termino.isoformat(),
                 cupos_totales, cupos_totales - reservados, id_paquete),
            )

    def eliminar(self, usuario, id_paquete):
        """HU-09 Eliminar paquete sin reservas vigentes (borrado lógico)."""
        exigir_admin(usuario)
        with self.conexion.abrir() as bd:
            self._buscar(bd, id_paquete)
            vigentes = bd.execute(
                "SELECT COUNT(*) FROM reserva WHERE paquete_id = ? AND estado = 'vigente'",
                (id_paquete,),
            ).fetchone()[0]
            if vigentes:
                raise ErrorNegocio(f"No se puede eliminar: tiene {vigentes} reservas vigentes.")
            bd.execute("UPDATE paquete SET activo = 0 WHERE id = ?", (id_paquete,))

    @staticmethod
    def _buscar(bd, id_paquete):
        fila = bd.execute("SELECT * FROM paquete WHERE id = ? AND activo = 1", (id_paquete,)).fetchone()
        if fila is None:
            raise ErrorNegocio(f"No existe el paquete con código {id_paquete}.")
        return fila


# ---------------------------------------------------------------- Reservas
class Reservas:
    def __init__(self, conexion):
        self.conexion = conexion

    def reservar(self, usuario, id_paquete, pasajeros):
        """HU-11 Reservar + HU-12 Guardar reserva y descontar cupos."""
        exigir_cliente(usuario)
        pasajeros = v.entero_positivo(pasajeros, "La cantidad de pasajeros")
        with self.conexion.abrir() as bd:
            paquete = bd.execute(
                "SELECT * FROM paquete WHERE id = ? AND activo = 1 AND fecha_inicio > ?",
                (id_paquete, date.today().isoformat()),
            ).fetchone()
            if paquete is None:
                raise ErrorNegocio("Ese paquete no existe o ya no está disponible.")

            # Descuenta cupos solo si alcanzan. Si otro cliente reservó justo antes,
            # rowcount es 0 y no se sobrevende.
            cursor = bd.execute(
                "UPDATE paquete SET cupos_disponibles = cupos_disponibles - ? "
                "WHERE id = ? AND cupos_disponibles >= ?",
                (pasajeros, id_paquete, pasajeros),
            )
            if cursor.rowcount == 0:
                raise ErrorNegocio(f"No hay cupos suficientes (quedan {paquete['cupos_disponibles']}).")

            monto = paquete["costo"] * pasajeros
            cursor = bd.execute(
                """INSERT INTO reserva (cliente_id, paquete_id, fecha, pasajeros, monto_total)
                   VALUES (?, ?, ?, ?, ?)""",
                (usuario.id, id_paquete, date.today().isoformat(), pasajeros, monto),
            )
            return cursor.lastrowid, monto

    def historial(self, usuario):
        """HU-13a: el cliente ve solo sus reservas. HU-13b: el administrador ve todas."""
        sql = """SELECT r.id, u.nombre, p.nombre, r.fecha, r.pasajeros, r.monto_total, r.estado
                 FROM reserva r
                 JOIN usuario u ON u.id = r.cliente_id
                 JOIN paquete p ON p.id = r.paquete_id"""
        parametros = ()
        if not usuario.es_administrador():
            sql += " WHERE r.cliente_id = ?"
            parametros = (usuario.id,)
        with self.conexion.abrir() as bd:
            filas = bd.execute(sql + " ORDER BY r.id", parametros).fetchall()
        return [Reserva(*fila) for fila in filas]

    def cancelar(self, usuario, id_reserva):
        """HU-14 Cancelar una reserva vigente antes del inicio del paquete y liberar cupos."""
        exigir_cliente(usuario)
        with self.conexion.abrir() as bd:
            reserva = bd.execute(
                """SELECT r.*, p.fecha_inicio FROM reserva r
                   JOIN paquete p ON p.id = r.paquete_id
                   WHERE r.id = ? AND r.cliente_id = ?""",
                (id_reserva, usuario.id),
            ).fetchone()
            if reserva is None:
                raise ErrorNegocio("No tienes una reserva con ese código.")
            if reserva["estado"] != "vigente":
                raise ErrorNegocio("Esa reserva ya está cancelada.")
            if date.fromisoformat(reserva["fecha_inicio"]) <= date.today():
                raise ErrorNegocio("El viaje ya comenzó; no se puede cancelar.")
            bd.execute("UPDATE reserva SET estado = 'cancelada' WHERE id = ?", (id_reserva,))
            bd.execute(
                "UPDATE paquete SET cupos_disponibles = cupos_disponibles + ? WHERE id = ?",
                (reserva["pasajeros"], reserva["paquete_id"]),
            )

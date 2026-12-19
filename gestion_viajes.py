"""Reglas del negocio: destinos, paquetes y reservas (HU-01 a HU-14).

Cada método revisa primero el permiso del usuario que inició sesión
(_verificar_permiso), aunque el menú ya oculte las opciones: así un cliente
nunca puede ejecutar una acción de administrador (HU-16, RNF-04).
"""
from datetime import datetime

import validaciones as v
from errores import ErrorAcceso, ErrorNegocio
from modelos import Destino, Reserva


class GestionViajes:
    """Coordina el modelo (clases del dominio) con la base de datos."""

    def __init__(self, base_datos, autenticacion):
        self._base = base_datos
        self._autenticacion = autenticacion

    # ================================================================ destinos
    def registrar_destino(self, destino):
        """HU-01: el código lo asigna la base de datos automáticamente."""
        self._verificar_permiso("gestionar_destinos")
        destino.validar_datos()
        self._base.guardar_destino(destino)
        return destino

    def modificar_destino(self, codigo, datos):
        """HU-02: los campos vacíos en 'datos' mantienen su valor actual."""
        self._verificar_permiso("gestionar_destinos")
        destino = self._buscar_destino(codigo)
        for campo in ("nombre", "descripcion", "actividades", "costo"):
            nuevo = getattr(datos, campo)
            if nuevo not in (None, ""):
                setattr(destino, campo, nuevo)
        destino.validar_datos()
        self._base.guardar_destino(destino)
        return destino

    def eliminar_destino(self, codigo, confirmado):
        """HU-03: pide confirmación y no elimina si está en un paquete con reservas vigentes."""
        self._verificar_permiso("gestionar_destinos")
        destino = self._buscar_destino(codigo)
        if not confirmado:
            return False
        destino.desactivar()
        self._base.guardar_destino(destino)
        return True

    def listar_destinos(self):
        """HU-04."""
        self._verificar_permiso("gestionar_destinos")
        return self._base.listar_destinos()

    # ================================================================ paquetes
    def crear_paquete(self, paquete):
        """HU-05, HU-06 y HU-07. 'paquete.destinos' puede traer códigos o destinos."""
        self._verificar_permiso("gestionar_paquetes")
        paquete.cambiar_destinos(self._resolver_destinos(paquete.destinos))
        paquete.validar_datos()
        self._base.guardar_paquete(paquete)
        return paquete

    def modificar_paquete(self, codigo, datos):
        """HU-09: se validan los datos nuevos y el costo se recalcula solo."""
        self._verificar_permiso("gestionar_paquetes")
        paquete = self._buscar_paquete(codigo)
        if datos.nombre:
            paquete.nombre = datos.nombre
        if datos.fecha_inicio:
            paquete.fecha_inicio = datos.fecha_inicio
        if datos.fecha_termino:
            paquete.fecha_termino = datos.fecha_termino
        if datos.cupos_disponibles not in (None, ""):
            paquete.cambiar_cupos(datos.cupos_disponibles)
        if datos.destinos:
            paquete.cambiar_destinos(self._resolver_destinos(datos.destinos))
        paquete.validar_datos()
        self._base.guardar_paquete(paquete)
        return paquete

    def eliminar_paquete(self, codigo, confirmado):
        """HU-09: no se elimina un paquete con reservas vigentes."""
        self._verificar_permiso("gestionar_paquetes")
        paquete = self._buscar_paquete(codigo)
        if not confirmado:
            return False
        paquete.desactivar()
        self._base.guardar_paquete(paquete)
        return True

    def listar_paquetes(self):
        """Todos los paquetes activos, para que el administrador los gestione."""
        self._verificar_permiso("gestionar_paquetes")
        return self._base.listar_paquetes()

    def consultar_paquetes_disponibles(self):
        """HU-08: solo paquetes con fecha de inicio futura y cupos libres."""
        self._verificar_permiso("consultar_paquetes")
        return [p for p in self._base.listar_paquetes() if p.esta_disponible()]

    # ================================================================ reservas
    def reservar(self, codigo_paquete, pasajeros):
        """HU-11 y HU-12: guarda la reserva 'vigente' y descuenta los cupos."""
        self._verificar_permiso("reservar")
        codigo_paquete = v.codigo(codigo_paquete, "El código del paquete")
        paquete = self._base.buscar_paquete(codigo_paquete)
        if paquete is None or not paquete.esta_disponible():
            raise ErrorNegocio("Ese paquete no existe o ya no está disponible.")
        cantidad = v.entero(pasajeros, "La cantidad de pasajeros",
                            maximo=v.PASAJEROS_MAXIMOS)
        reserva = Reserva(None, self._autenticacion.obtener_usuario_actual(), paquete,
                          datetime.now().replace(microsecond=0), cantidad)
        reserva.validar_pasajeros()
        self._base.guardar_reserva(reserva)
        paquete.descontar_cupos(cantidad)
        return reserva

    def consultar_reservas(self):
        """HU-13a: el cliente ve solo las suyas. HU-13b: el administrador ve todas."""
        if self._autenticacion.tiene_permiso("ver_todas_las_reservas"):
            return self._base.listar_reservas()
        self._verificar_permiso("ver_mis_reservas")
        usuario = self._autenticacion.obtener_usuario_actual()
        return self._base.listar_reservas(cliente_id=usuario.id)

    def cancelar_reserva(self, codigo_reserva):
        """HU-14: solo reservas propias, vigentes y antes del inicio del viaje."""
        self._verificar_permiso("cancelar_reserva")
        codigo_reserva = v.codigo(codigo_reserva, "El código de la reserva")
        usuario = self._autenticacion.obtener_usuario_actual()
        reserva = self._base.buscar_reserva(codigo_reserva, usuario.id)
        if reserva is None:
            raise ErrorNegocio("No tienes una reserva con ese código.")
        reserva.cancelar()
        self._base.guardar_reserva(reserva)
        return reserva

    # ================================================================ privados
    def _verificar_permiso(self, accion):
        if self._autenticacion.obtener_usuario_actual() is None:
            raise ErrorAcceso("Debes iniciar sesión para usar esta opción.")
        if not self._autenticacion.tiene_permiso(accion):
            raise ErrorNegocio("No tienes permiso para esta acción.")

    def _buscar_destino(self, codigo):
        codigo = v.codigo(codigo, "El código del destino")
        destino = self._base.buscar_destino(codigo)
        if destino is None:
            raise ErrorNegocio(f"No existe un destino con el código {codigo}.")
        return destino

    def _buscar_paquete(self, codigo):
        codigo = v.codigo(codigo, "El código del paquete")
        paquete = self._base.buscar_paquete(codigo)
        if paquete is None:
            raise ErrorNegocio(f"No existe un paquete con el código {codigo}.")
        return paquete

    def _resolver_destinos(self, destinos):
        """Convierte códigos en destinos activos. Mantiene los repetidos para que
        validar_datos() avise si se eligió el mismo destino dos veces."""
        resultado = []
        for elemento in destinos:
            codigo = elemento.codigo if isinstance(elemento, Destino) else elemento
            resultado.append(self._buscar_destino(codigo))
        return resultado

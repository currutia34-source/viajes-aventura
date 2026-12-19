"""Clases del dominio, según el diagrama de clases UML (RNF-07).

- Usuario es una clase abstracta: no se crean usuarios "genéricos".
- Administrador y Cliente heredan de Usuario y responden de forma distinta a
  tiene_permiso() y opciones_menu() (polimorfismo).
- Los atributos son privados (prefijo _) y se leen con propiedades
  (encapsulamiento). Solo se pueden cambiar con métodos que validan las reglas.

Los nombres de los métodos del UML (por ejemplo calcularCosto) se escriben en
snake_case (calcular_costo) porque así lo pide la guía de estilo PEP 8.
"""
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta

import validaciones as v
from errores import ErrorNegocio, ErrorValidacion

ESTADO_VIGENTE = "vigente"
ESTADO_CANCELADA = "cancelada"


# ===================================================================== Usuarios
class Usuario(ABC):
    """Persona que usa el sistema. Clase abstracta (no se instancia)."""

    PERFIL = ""

    def __init__(self, id_usuario, nombre, rut, correo, clave_hash="",
                 intentos_fallidos=0, bloqueo_hasta=None):
        self._id = id_usuario
        self._nombre = nombre
        self._rut = rut
        self._correo = correo
        self._clave_hash = clave_hash
        self._intentos_fallidos = intentos_fallidos
        self._bloqueo_hasta = bloqueo_hasta

    # --------------------------------------------------- fábrica
    @staticmethod
    def crear(perfil, *args, **kwargs):
        """Devuelve un Administrador o un Cliente según el perfil guardado."""
        clases = {Administrador.PERFIL: Administrador, Cliente.PERFIL: Cliente}
        if perfil not in clases:
            raise ErrorValidacion(f"Perfil desconocido: {perfil}.")
        return clases[perfil](*args, **kwargs)

    # --------------------------------------------------- propiedades (solo lectura)
    @property
    def id(self):
        return self._id

    @property
    def nombre(self):
        return self._nombre

    @property
    def rut(self):
        return self._rut

    @property
    def correo(self):
        return self._correo

    @property
    def clave_hash(self):
        return self._clave_hash

    @property
    def perfil(self):
        return self.PERFIL

    @property
    def intentos_fallidos(self):
        return self._intentos_fallidos

    @property
    def bloqueo_hasta(self):
        return self._bloqueo_hasta

    def asignar_id(self, id_usuario):
        """La base de datos entrega el id al guardar un usuario nuevo."""
        self._id = id_usuario

    # --------------------------------------------------- métodos del UML
    def validar_datos(self):
        """Valida nombre, RUT y correo antes de guardar (HU-10, HU-18)."""
        self._nombre = v.texto(self._nombre, "El nombre")
        self._rut = v.rut(self._rut)
        self._correo = v.correo(self._correo)
        return True

    def es_administrador(self):
        return False

    def esta_bloqueado(self, ahora=None):
        """True si la cuenta sigue bloqueada por intentos fallidos (RNF-05)."""
        ahora = ahora or datetime.now()
        return self._bloqueo_hasta is not None and self._bloqueo_hasta > ahora

    def registrar_intento_fallido(self, max_intentos, minutos_bloqueo, ahora=None):
        """Suma un intento fallido. Devuelve True si la cuenta quedó bloqueada."""
        ahora = ahora or datetime.now()
        self._intentos_fallidos += 1
        if self._intentos_fallidos >= max_intentos:
            self._bloqueo_hasta = ahora + timedelta(minutes=minutos_bloqueo)
            self._intentos_fallidos = 0
            return True
        return False

    def limpiar_intentos(self):
        """Tras un inicio de sesión correcto se borran los intentos fallidos."""
        self._intentos_fallidos = 0
        self._bloqueo_hasta = None

    # --------------------------------------------------- polimorfismo
    @abstractmethod
    def permisos(self):
        """Conjunto de acciones que puede hacer este perfil (HU-16)."""

    def tiene_permiso(self, accion):
        return accion in self.permisos()

    def __str__(self):
        return f"{self._nombre} ({self.PERFIL})"


class Administrador(Usuario):
    """Gestiona destinos y paquetes, y consulta las reservas de todos."""

    PERFIL = "administrador"
    PERMISOS = frozenset({"gestionar_destinos", "gestionar_paquetes",
                          "ver_todas_las_reservas"})

    def es_administrador(self):
        return True

    def permisos(self):
        return self.PERMISOS


class Cliente(Usuario):
    """Consulta paquetes, reserva y ve o cancela solo sus propias reservas."""

    PERFIL = "cliente"
    PERMISOS = frozenset({"consultar_paquetes", "reservar",
                          "ver_mis_reservas", "cancelar_reserva"})

    def permisos(self):
        return self.PERMISOS


# ===================================================================== Destino
class Destino:
    """Lugar turístico que se puede incluir en paquetes (HU-01 a HU-04)."""

    def __init__(self, codigo, nombre, descripcion, actividades, costo,
                 activo=True, paquetes_con_reservas=None):
        self._codigo = codigo
        self.nombre = nombre
        self.descripcion = descripcion
        self.actividades = actividades
        self.costo = costo
        self._activo = activo
        # Nombres de los paquetes con reservas vigentes que lo incluyen.
        # Los carga BaseDatos y sirve para puede_eliminarse() (HU-03).
        self._paquetes_con_reservas = list(paquetes_con_reservas or [])

    @property
    def codigo(self):
        return self._codigo

    @property
    def activo(self):
        return self._activo

    @property
    def paquetes_con_reservas(self):
        return list(self._paquetes_con_reservas)

    def asignar_codigo(self, codigo):
        self._codigo = codigo

    def validar_datos(self):
        """Nombre, descripción y actividades obligatorios; costo mayor que cero."""
        self.nombre = v.texto(self.nombre, "El nombre")
        self.descripcion = v.texto(self.descripcion, "La descripción", maximo=300)
        self.actividades = v.texto(self.actividades, "Las actividades", maximo=300)
        self.costo = v.entero(self.costo, "El costo", maximo=v.COSTO_MAXIMO)
        return True

    def puede_eliminarse(self):
        """No se elimina si está en un paquete con reservas vigentes (RF-03)."""
        return not self._paquetes_con_reservas

    def desactivar(self):
        """Borrado lógico: deja de aparecer, pero las reservas antiguas no se rompen."""
        if not self.puede_eliminarse():
            raise ErrorNegocio(
                "No se puede eliminar el destino: forma parte del paquete "
                f"{', '.join(self._paquetes_con_reservas)}, que tiene reservas vigentes.")
        self._activo = False


# ===================================================================== Paquete
class PaqueteTuristico:
    """Viaje que combina 2 o más destinos (HU-05 a HU-09)."""

    MINIMO_DESTINOS = 2

    def __init__(self, codigo, nombre, fecha_inicio, fecha_termino,
                 cupos_disponibles, destinos=None, activo=True,
                 reservas_vigentes=0):
        self._codigo = codigo
        self.nombre = nombre
        self.fecha_inicio = fecha_inicio
        self.fecha_termino = fecha_termino
        self._cupos_disponibles = cupos_disponibles
        self._destinos = list(destinos or [])
        self._activo = activo
        self._reservas_vigentes = reservas_vigentes

    @property
    def codigo(self):
        return self._codigo

    @property
    def cupos_disponibles(self):
        return self._cupos_disponibles

    @property
    def destinos(self):
        return list(self._destinos)

    @property
    def activo(self):
        return self._activo

    def asignar_codigo(self, codigo):
        self._codigo = codigo

    def cambiar_destinos(self, destinos):
        self._destinos = list(destinos)

    def cambiar_cupos(self, cupos):
        self._cupos_disponibles = cupos

    # --------------------------------------------------- métodos del UML
    def calcular_costo(self):
        """HU-07: el costo es la suma de los costos de sus destinos.

        No se guarda en la base de datos: se calcula cada vez. Así, si cambia
        el costo de un destino, el paquete se actualiza solo. Las reservas ya
        hechas guardan su propio monto y no cambian.
        """
        return sum(destino.costo for destino in self._destinos)

    def esta_disponible(self, hoy=None):
        """HU-08: activo, con fecha de inicio futura y con cupos libres."""
        hoy = hoy or date.today()
        return self._activo and self.fecha_inicio > hoy and self._cupos_disponibles > 0

    def descontar_cupos(self, cantidad):
        if cantidad > self._cupos_disponibles:
            raise ErrorNegocio(
                f"No hay cupos suficientes: quedan {self._cupos_disponibles}.")
        self._cupos_disponibles -= cantidad

    def devolver_cupos(self, cantidad):
        self._cupos_disponibles += cantidad

    def tiene_reservas_vigentes(self):
        return self._reservas_vigentes > 0

    def puede_eliminarse(self):
        return not self.tiene_reservas_vigentes()

    def desactivar(self):
        """Borrado lógico del paquete (HU-09)."""
        if not self.puede_eliminarse():
            raise ErrorNegocio(
                "No se puede eliminar el paquete: tiene "
                f"{self._reservas_vigentes} reserva(s) vigente(s).")
        self._activo = False

    def validar_datos(self, hoy=None):
        """HU-05, HU-06 y HU-18: nombre, fechas, cupos y al menos 2 destinos distintos."""
        self.nombre = v.texto(self.nombre, "El nombre del paquete")
        v.rango_fechas(self.fecha_inicio, self.fecha_termino, hoy)
        self._cupos_disponibles = v.entero(
            self._cupos_disponibles, "La cantidad de cupos", maximo=v.CUPOS_MAXIMOS)
        codigos = [d.codigo for d in self._destinos]
        if len(codigos) != len(set(codigos)):
            raise ErrorValidacion("No puedes elegir el mismo destino dos veces.")
        if len(codigos) < self.MINIMO_DESTINOS:
            raise ErrorValidacion(
                f"El paquete debe tener al menos {self.MINIMO_DESTINOS} destinos distintos.")
        return True


# ===================================================================== Reserva
class Reserva:
    """Reserva de un cliente para un paquete (HU-11 a HU-14)."""

    def __init__(self, codigo, cliente, paquete, fecha, cantidad_pasajeros,
                 monto_total=None, estado=ESTADO_VIGENTE):
        self._codigo = codigo
        self._cliente = cliente
        self._paquete = paquete
        self._fecha = fecha
        self._cantidad_pasajeros = cantidad_pasajeros
        # El monto se fija al crear la reserva y no cambia después ({readOnly}).
        self._monto_total = (monto_total if monto_total is not None
                             else paquete.calcular_costo() * cantidad_pasajeros)
        self._estado = estado

    @property
    def codigo(self):
        return self._codigo

    @property
    def cliente(self):
        return self._cliente

    @property
    def paquete(self):
        return self._paquete

    @property
    def fecha(self):
        return self._fecha

    @property
    def cantidad_pasajeros(self):
        return self._cantidad_pasajeros

    @property
    def monto_total(self):
        return self._monto_total

    @property
    def estado(self):
        return self._estado

    def asignar_codigo(self, codigo):
        self._codigo = codigo

    def validar_pasajeros(self):
        """Al menos 1 pasajero y no más que los cupos que quedan (HU-11)."""
        self._cantidad_pasajeros = v.entero(
            self._cantidad_pasajeros, "La cantidad de pasajeros",
            maximo=v.PASAJEROS_MAXIMOS)
        if self._cantidad_pasajeros > self._paquete.cupos_disponibles:
            raise ErrorNegocio(
                "No hay cupos suficientes: quedan "
                f"{self._paquete.cupos_disponibles}.")
        return True

    def puede_cancelarse(self, hoy=None):
        hoy = hoy or date.today()
        return self._estado == ESTADO_VIGENTE and self._paquete.fecha_inicio > hoy

    def cancelar(self, hoy=None):
        """HU-14: pasa a 'cancelada' y devuelve los cupos al paquete."""
        if self._estado != ESTADO_VIGENTE:
            raise ErrorNegocio("Esa reserva ya está cancelada.")
        if not self.puede_cancelarse(hoy):
            raise ErrorNegocio("El viaje ya comenzó; la reserva no se puede cancelar.")
        self._estado = ESTADO_CANCELADA
        self._paquete.devolver_cupos(self._cantidad_pasajeros)

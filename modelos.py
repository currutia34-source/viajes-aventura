"""Clases del dominio (coinciden con el diagrama de clases y las tablas)."""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Usuario:
    id: int
    nombre: str
    rut: str
    correo: str
    rol: str

    def es_administrador(self):
        return self.rol == "administrador"


class Administrador(Usuario):
    """Gestiona destinos y paquetes, y ve todas las reservas."""


class Cliente(Usuario):
    """Reserva paquetes y ve solo sus propias reservas."""


@dataclass
class Destino:
    id: int
    nombre: str
    descripcion: str
    actividades: str
    costo: int


@dataclass
class PaqueteTuristico:
    id: int
    nombre: str
    fecha_inicio: date
    fecha_termino: date
    cupos_totales: int
    cupos_disponibles: int
    costo: int
    destinos: list = field(default_factory=list)

    @staticmethod
    def calcular_costo(destinos):
        """HU-07: el costo del paquete es la suma de sus destinos."""
        return sum(d.costo for d in destinos)


@dataclass
class Reserva:
    id: int
    cliente: str
    paquete: str
    fecha: str
    pasajeros: int
    monto_total: int
    estado: str

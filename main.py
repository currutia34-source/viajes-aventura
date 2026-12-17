"""Sistema Viajes Aventura: programa principal con los menús de consola.

Ejecutar con:  python main.py
"""
import sqlite3
from datetime import date
from getpass import getpass

from conexion import Conexion
from operaciones import Destinos, ErrorNegocio, Paquetes, Reservas
from seguridad import Autenticacion, ErrorAcceso
from validaciones import ErrorValidacion

conexion = Conexion()
autenticacion = Autenticacion(conexion)
destinos = Destinos(conexion)
paquetes = Paquetes(conexion, destinos)
reservas = Reservas(conexion)


# ----------------------------------------------------------- utilidades
def pedir(mensaje):
    return input(f"{mensaje}: ").strip()


def confirmar(mensaje):
    return pedir(f"{mensaje} (s/n)").lower() == "s"


def ejecutar(accion, *args):
    """Ejecuta una acción y muestra cualquier error sin que el programa se caiga.
    Devuelve el resultado (o True) si salió bien, y None si hubo un error."""
    try:
        resultado = accion(*args)
        return True if resultado is None else resultado
    except (ErrorValidacion, ErrorNegocio, ErrorAcceso) as error:
        print(f"  ✗ {error}")
    except sqlite3.Error:
        # No se muestran detalles técnicos al usuario (no dar pistas a un atacante)
        print("  ✗ Ocurrió un problema con la base de datos. Intenta de nuevo.")
    return None


def pesos(monto):
    """Formato chileno: 1110000 -> $1.110.000"""
    return f"${monto:,}".replace(",", ".")


def mostrar_destinos():
    lista = destinos.listar()
    if not lista:
        print("  No hay destinos registrados.")
    for d in lista:
        print(f"  [{d.id}] {d.nombre} - {pesos(d.costo)} - {d.actividades}")


def mostrar_paquetes(solo_disponibles):
    lista = paquetes.listar(solo_disponibles)
    if not lista:
        print("  No hay paquetes para mostrar.")
    for p in lista:
        print(f"  [{p.id}] {p.nombre}: {', '.join(p.destinos)}")
        print(f"       {p.fecha_inicio:%d-%m-%Y} al {p.fecha_termino:%d-%m-%Y} | "
              f"{pesos(p.costo)} por persona | cupos: {p.cupos_disponibles}/{p.cupos_totales}")


def mostrar_reservas(usuario):
    lista = reservas.historial(usuario)
    if not lista:
        print("  No hay reservas.")
    for r in lista:
        fecha = date.fromisoformat(r.fecha).strftime("%d-%m-%Y")
        print(f"  [{r.id}] {r.cliente} | {r.paquete} | {fecha} | "
              f"{r.pasajeros} pasajeros | {pesos(r.monto_total)} | {r.estado}")


# ----------------------------------------------------------- acciones del administrador
def registrar_destino(admin):
    datos = [pedir("Nombre"), pedir("Descripción"), pedir("Actividades"), pedir("Costo")]
    if ejecutar(destinos.registrar, admin, *datos):
        print("  ✓ Destino registrado.")


def modificar_destino(admin):
    mostrar_destinos()
    codigo = pedir("Código del destino a modificar")
    datos = [pedir("Nuevo nombre"), pedir("Nueva descripción"),
             pedir("Nuevas actividades"), pedir("Nuevo costo")]
    if ejecutar(destinos.modificar, admin, codigo, *datos):
        print("  ✓ Destino modificado.")


def eliminar_destino(admin):
    mostrar_destinos()
    codigo = pedir("Código del destino a eliminar")
    if confirmar("¿Seguro que quieres eliminarlo?") and ejecutar(destinos.eliminar, admin, codigo):
        print("  ✓ Destino eliminado.")


def crear_paquete(admin):
    mostrar_destinos()
    nombre = pedir("Nombre del paquete")
    codigos = pedir("Códigos de los destinos, separados por coma (ej: 1,3)")
    try:
        ids = [int(c) for c in codigos.split(",") if c.strip()]
    except ValueError:
        print("  ✗ Los códigos deben ser números separados por coma.")
        return
    datos = [pedir("Fecha de inicio (DD-MM-AAAA)"), pedir("Fecha de término (DD-MM-AAAA)"), pedir("Cupos")]
    if ejecutar(paquetes.crear, admin, nombre, ids, *datos):
        print("  ✓ Paquete creado. El costo se calculó sumando sus destinos.")


def modificar_paquete(admin):
    mostrar_paquetes(False)
    codigo = pedir("Código del paquete a modificar")
    datos = [pedir("Nuevo nombre"), pedir("Nueva fecha de inicio (DD-MM-AAAA)"),
             pedir("Nueva fecha de término (DD-MM-AAAA)"), pedir("Cupos totales")]
    if ejecutar(paquetes.modificar, admin, codigo, *datos):
        print("  ✓ Paquete modificado.")


def eliminar_paquete(admin):
    mostrar_paquetes(False)
    codigo = pedir("Código del paquete a eliminar")
    if confirmar("¿Seguro que quieres eliminarlo?") and ejecutar(paquetes.eliminar, admin, codigo):
        print("  ✓ Paquete eliminado.")


# ----------------------------------------------------------- acciones del cliente
def reservar(cliente):
    mostrar_paquetes(True)
    resultado = ejecutar(reservas.reservar, cliente, pedir("Código del paquete"), pedir("Cantidad de pasajeros"))
    if resultado:
        codigo, monto = resultado
        print(f"  ✓ Reserva {codigo} guardada. Total: {pesos(monto)}")


def cancelar_reserva(cliente):
    mostrar_reservas(cliente)
    codigo = pedir("Código de la reserva a cancelar")
    if confirmar("¿Seguro que quieres cancelarla?") and ejecutar(reservas.cancelar, cliente, codigo):
        print("  ✓ Reserva cancelada. Los cupos quedaron libres.")


# ----------------------------------------------------------- menús (HU-16)
MENU_ADMIN = {
    "1": ("Registrar destino", registrar_destino),
    "2": ("Ver destinos", lambda u: ejecutar(mostrar_destinos)),
    "3": ("Modificar destino", modificar_destino),
    "4": ("Eliminar destino", eliminar_destino),
    "5": ("Crear paquete", crear_paquete),
    "6": ("Ver paquetes", lambda u: ejecutar(mostrar_paquetes, False)),
    "7": ("Modificar paquete", modificar_paquete),
    "8": ("Eliminar paquete", eliminar_paquete),
    "9": ("Ver reservas de todos los clientes", lambda u: ejecutar(mostrar_reservas, u)),
}

MENU_CLIENTE = {
    "1": ("Ver paquetes disponibles", lambda u: ejecutar(mostrar_paquetes, True)),
    "2": ("Reservar un paquete", reservar),
    "3": ("Ver mis reservas", lambda u: ejecutar(mostrar_reservas, u)),
    "4": ("Cancelar una reserva", cancelar_reserva),
}


def menu_usuario(usuario):
    """Muestra solo las opciones del perfil del usuario (HU-16)."""
    opciones = MENU_ADMIN if usuario.es_administrador() else MENU_CLIENTE
    while True:
        print(f"\n--- {usuario.nombre} ({usuario.rol}) ---")
        for tecla, (texto, _) in opciones.items():
            print(f"{tecla}. {texto}")
        print("0. Cerrar sesión")
        opcion = pedir("Opción")
        if opcion == "0":
            print("  Sesión cerrada.")  # HU-17
            return
        if opcion in opciones:
            opciones[opcion][1](usuario)
        else:
            print("  ✗ Opción no válida.")


def registrarse():
    print("\nCrear cuenta de cliente")
    datos = [pedir("Nombre"), pedir("RUT (ej: 12345678-5)"), pedir("Correo")]
    clave = getpass("Contraseña (mín. 8 caracteres, letras y números): ")
    if getpass("Repite la contraseña: ") != clave:
        print("  ✗ Las contraseñas no coinciden.")
        return
    if ejecutar(autenticacion.registrar, *datos, clave):
        print("  ✓ Cuenta creada. Ya puedes iniciar sesión.")


def iniciar_sesion():
    correo = pedir("Correo")
    clave = getpass("Contraseña: ")
    usuario = ejecutar(autenticacion.iniciar_sesion, correo, clave)
    if usuario:
        menu_usuario(usuario)


def main():
    conexion.crear_tablas()
    while True:
        print("\n=== Viajes Aventura ===")
        print("1. Iniciar sesión\n2. Registrarme como cliente\n0. Salir")
        opcion = pedir("Opción")
        if opcion == "1":
            iniciar_sesion()
        elif opcion == "2":
            registrarse()
        elif opcion == "0":
            print("¡Hasta pronto!")
            break
        else:
            print("  ✗ Opción no válida.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma cerrado.")

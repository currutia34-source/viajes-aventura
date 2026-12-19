"""Carga datos de ejemplo para la demostración (VA-21).

Ejecutar una sola vez, después de copiar .env.example como .env:
    python datos_prueba.py

Usa las mismas clases que el programa, así que los datos pasan por las mismas
validaciones. Las contraseñas se leen del .env: no quedan escritas en el código.
"""
import os
import sys
from datetime import date, timedelta

from autenticacion import Autenticacion
from base_datos import BaseDatos
from errores import ErrorViajesAventura
from gestion_viajes import GestionViajes
from modelos import Destino, PaqueteTuristico


def cargar():
    base = BaseDatos()
    for aviso in base.avisos:
        print(f"[AVISO] {aviso}")
    base.inicializar()
    auth = Autenticacion(base)
    aviso = auth.asegurar_administrador()
    if aviso:
        print(f"[ERROR] {aviso}")
        return 1
    if base.listar_destinos():
        print("La base ya tiene datos de ejemplo; no se cargó nada.")
        return 0
    clave_demo = os.getenv("CLAVE_CLIENTES_DEMO", "")
    if not clave_demo:
        print("[ERROR] Falta CLAVE_CLIENTES_DEMO en el archivo .env (copia .env.example).")
        return 1

    auth.registrar("Ana Pérez", "12345678-5", "ana@correo.cl", clave_demo)
    auth.registrar("Luis Soto", "9876543-3", "luis@correo.cl", clave_demo)

    gestion = GestionViajes(base, auth)
    auth.iniciar_sesion(base.configuracion["admin_correo"], base.configuracion["admin_clave"])
    d1 = gestion.registrar_destino(Destino(
        None, "Torres del Paine", "Parque nacional en la Patagonia", "Trekking, kayak", 250000))
    d2 = gestion.registrar_destino(Destino(
        None, "San Pedro de Atacama", "Desierto y salares del norte",
        "Géiseres, sandboarding", 180000))
    d3 = gestion.registrar_destino(Destino(None, "Pucón", "Lagos y volcanes del sur",
                                           "Rafting, termas", 120000))
    d4 = gestion.registrar_destino(Destino(None, "Valle del Elqui", "Valle y observatorios",
                                           "Astroturismo, cabalgatas", 90000))
    hoy = date.today()
    gestion.crear_paquete(PaqueteTuristico(None, "Sur extremo", hoy + timedelta(days=30),
                                           hoy + timedelta(days=37), 10, [d1.codigo, d3.codigo]))
    gestion.crear_paquete(PaqueteTuristico(None, "Norte grande", hoy + timedelta(days=45),
                                           hoy + timedelta(days=50), 4, [d2.codigo, d4.codigo]))
    auth.cerrar_sesion()

    print("Datos de ejemplo cargados: 1 administrador, 2 clientes, 4 destinos y 2 paquetes.")
    print(f"Administrador: {base.configuracion['admin_correo']}  |  "
          "Clientes: ana@correo.cl y luis@correo.cl")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(cargar())
    except ErrorViajesAventura as error:
        print(f"[ERROR] {error}")
        sys.exit(1)

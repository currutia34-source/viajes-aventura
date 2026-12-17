"""Carga datos de ejemplo para la demo y las pruebas (VA-21).

Ejecutar una sola vez:  python datos_prueba.py
Las contraseñas se leen del archivo .env; no quedan escritas en el código.
"""
import os
from datetime import date, timedelta

from conexion import Conexion
from modelos import Administrador
from operaciones import Destinos, Paquetes
from seguridad import Autenticacion


def cargar():
    conexion = Conexion()
    conexion.crear_tablas()
    with conexion.abrir() as bd:
        if bd.execute("SELECT COUNT(*) FROM usuario").fetchone()[0]:
            print("La base ya tiene datos; no se cargó nada.")
            return

    auth = Autenticacion(conexion)
    admin_correo = os.getenv("ADMIN_CORREO", "admin@viajesaventura.cl")
    admin_clave = os.getenv("ADMIN_CLAVE")
    clave_demo = os.getenv("CLAVE_CLIENTES_DEMO")
    if not admin_clave or not clave_demo:
        print("Falta ADMIN_CLAVE o CLAVE_CLIENTES_DEMO en el archivo .env (copia .env.example).")
        return

    # La cuenta de administrador solo se crea aquí; nadie puede registrarse como admin.
    id_admin = auth.registrar("Administrador", "11111111-1", admin_correo, admin_clave, rol="administrador")
    auth.registrar("Ana Pérez", "12345678-5", "ana@correo.cl", clave_demo)
    auth.registrar("Luis Soto", "9876543-3", "luis@correo.cl", clave_demo)

    admin = Administrador(id_admin, "Administrador", "11111111-1", admin_correo, "administrador")
    destinos = Destinos(conexion)
    d1 = destinos.registrar(admin, "Torres del Paine", "Parque nacional en la Patagonia", "Trekking, kayak", 250000)
    d2 = destinos.registrar(admin, "San Pedro de Atacama", "Desierto y salares del norte", "Géiseres, sandboarding", 180000)
    d3 = destinos.registrar(admin, "Pucón", "Lagos y volcanes del sur", "Rafting, termas", 120000)

    hoy = date.today()
    fmt = lambda d: d.strftime("%d-%m-%Y")
    paquetes = Paquetes(conexion, destinos)
    paquetes.crear(admin, "Sur extremo", [d1, d3], fmt(hoy + timedelta(days=30)), fmt(hoy + timedelta(days=37)), 10)
    paquetes.crear(admin, "Norte grande", [d2], fmt(hoy + timedelta(days=45)), fmt(hoy + timedelta(days=50)), 4)

    print("Datos de prueba cargados: 1 administrador, 2 clientes, 3 destinos y 2 paquetes.")
    print(f"Administrador: {admin_correo}  |  Clientes: ana@correo.cl y luis@correo.cl")


if __name__ == "__main__":
    cargar()

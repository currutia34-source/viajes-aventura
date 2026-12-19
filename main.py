"""Sistema Viajes Aventura: punto de entrada del programa.

Ejecutar con:  python main.py

Antes de abrir los menús revisa la versión de Python, las librerías, el
archivo .env y la base de datos. Si algo falla, muestra qué hacer en vez de
cerrarse con un error técnico (RNF-08, RNF-10).
"""
import sys

VERSION_MINIMA = (3, 10)


def verificar_librerias():
    """Devuelve True si están instaladas las librerías de requirements.txt."""
    faltantes = []
    for modulo, paquete in (("bcrypt", "bcrypt"), ("dotenv", "python-dotenv")):
        try:
            __import__(modulo)
        except ImportError:
            faltantes.append(paquete)
    if faltantes:
        print(f"[ERROR] Falta instalar: {', '.join(faltantes)}.")
        print("        Ejecuta en la carpeta del proyecto:  pip install -r requirements.txt")
        return False
    return True


def main():
    if sys.version_info < VERSION_MINIMA:
        print("[ERROR] Se necesita Python 3.10 o superior. "
              f"Tienes Python {sys.version_info.major}.{sys.version_info.minor}.")
        return 1
    if not verificar_librerias():
        return 1

    # Se importan aquí para que el aviso de librerías faltantes salga primero.
    from autenticacion import Autenticacion
    from base_datos import BaseDatos
    from errores import ErrorViajesAventura, registrar_error
    from gestion_viajes import GestionViajes
    from menu import Menu

    try:
        base = BaseDatos()
        for aviso in base.avisos:
            print(f"[AVISO] {aviso}")
        base.inicializar()
        autenticacion = Autenticacion(base)
        aviso = autenticacion.asegurar_administrador()
        if aviso:
            print(f"[AVISO] {aviso}")
        Menu(autenticacion, GestionViajes(base, autenticacion)).iniciar()
    except ErrorViajesAventura as error:
        print(f"[ERROR] {error}")
        print("        El programa no puede continuar. Corrige el problema y vuelve a abrirlo.")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma cerrado. ¡Hasta pronto!")
    except Exception:
        registrar_error("Error inesperado al iniciar el programa")
        print("[ERROR] Ocurrió un error inesperado y el programa debe cerrarse. "
              "El detalle quedó en el archivo errores.log.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Excepciones propias del sistema Viajes Aventura.

Cada tipo de error tiene su propia clase para que el menú pueda mostrar un
mensaje claro al usuario sin cerrar el programa (RNF-08).
"""


class ErrorViajesAventura(Exception):
    """Clase base de todos los errores del sistema."""


class ErrorValidacion(ErrorViajesAventura):
    """El usuario ingresó un dato inválido (HU-18 / RF-18)."""


class ErrorNegocio(ErrorViajesAventura):
    """La acción no se puede hacer: sin permiso, sin cupos, código inexistente, etc."""


class ErrorAcceso(ErrorViajesAventura):
    """Credenciales incorrectas, campos vacíos o cuenta bloqueada (RNF-05)."""


class ErrorBaseDatos(ErrorViajesAventura):
    """No se pudo leer o escribir en la base de datos.

    El mensaje es para el usuario y no incluye detalles técnicos; el detalle
    queda en el archivo errores.log para el equipo de desarrollo.
    """


class ErrorConfiguracion(ErrorViajesAventura):
    """Falta el archivo de esquema, una variable del .env o una librería."""


def registrar_error(mensaje):
    """Guarda el detalle técnico de un error en errores.log (junto al programa).

    El usuario solo ve un mensaje simple; el detalle sirve para que el equipo
    encuentre la causa. Nunca se registran contraseñas. Si el archivo no se
    puede escribir, el programa sigue funcionando igual.
    """
    import logging
    import os
    from pathlib import Path

    registro = logging.getLogger("viajes_aventura")
    ruta = os.getenv("RUTA_LOG") or str(Path(__file__).with_name("errores.log"))
    if getattr(registro, "ruta_actual", None) != ruta:
        for anterior in list(registro.handlers):
            registro.removeHandler(anterior)
            anterior.close()
        try:
            manejador = logging.FileHandler(ruta, encoding="utf-8", delay=True)
        except OSError:
            manejador = logging.NullHandler()
        manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        registro.addHandler(manejador)
        registro.setLevel(logging.INFO)
        registro.propagate = False
        registro.ruta_actual = ruta
    try:
        registro.error(mensaje, exc_info=True)
    except Exception:  # el registro nunca debe botar el programa
        pass

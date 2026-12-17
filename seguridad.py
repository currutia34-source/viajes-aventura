"""Cuentas y acceso seguro: registro, inicio de sesión y bloqueo.

HU-10 Registrarse, HU-15a/15b Iniciar sesión, RNF-01 (bcrypt), RNF-05 (bloqueo).
"""
import os
from datetime import datetime, timedelta

import bcrypt

import validaciones as v
from modelos import Administrador, Cliente

MAX_INTENTOS = int(os.getenv("MAX_INTENTOS", "3"))
MINUTOS_BLOQUEO = int(os.getenv("MINUTOS_BLOQUEO", "5"))

# Hash cualquiera: se usa cuando el correo no existe, para que la respuesta
# tarde lo mismo y no revele qué correos están registrados.
_HASH_FALSO = bcrypt.hashpw(b"no-existe", bcrypt.gensalt())


class ErrorAcceso(Exception):
    """Credenciales incorrectas o cuenta bloqueada."""


def generar_hash(clave):
    """bcrypt agrega una sal aleatoria y guarda todo en un solo texto."""
    return bcrypt.hashpw(clave.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_clave(clave, clave_hash):
    clave_bytes = clave.encode("utf-8")
    if len(clave_bytes) > 72:          # bcrypt no acepta claves más largas
        return False
    return bcrypt.checkpw(clave_bytes, clave_hash.encode("utf-8"))


class Autenticacion:
    def __init__(self, conexion):
        self.conexion = conexion

    def registrar(self, nombre, rut, correo, clave, rol="cliente"):
        """Valida los datos y crea la cuenta. Devuelve el id del nuevo usuario."""
        nombre = v.texto(nombre, "El nombre")
        rut = v.rut(rut)
        correo = v.correo(correo)
        clave = v.clave(clave)
        with self.conexion.abrir() as bd:
            existe = bd.execute(
                "SELECT 1 FROM usuario WHERE correo = ? OR rut = ?", (correo, rut)
            ).fetchone()
            if existe:
                raise v.ErrorValidacion("Ya existe una cuenta con ese correo o RUT.")
            cursor = bd.execute(
                "INSERT INTO usuario (nombre, rut, correo, clave_hash, rol) VALUES (?, ?, ?, ?, ?)",
                (nombre, rut, correo, generar_hash(clave), rol),
            )
            return cursor.lastrowid

    def iniciar_sesion(self, correo, clave):
        """Devuelve un Administrador o un Cliente. Lanza ErrorAcceso si algo falla."""
        correo = (correo or "").strip().lower()
        error = None
        with self.conexion.abrir() as bd:
            fila = bd.execute("SELECT * FROM usuario WHERE correo = ?", (correo,)).fetchone()
            ahora = datetime.now()

            if fila is None:
                verificar_clave(clave, _HASH_FALSO.decode())
                error = "Correo o contraseña incorrectos."

            elif fila["bloqueado_hasta"] and datetime.fromisoformat(fila["bloqueado_hasta"]) > ahora:
                error = "Cuenta bloqueada temporalmente. Intenta más tarde."

            elif not verificar_clave(clave, fila["clave_hash"]):
                intentos = fila["intentos_fallidos"] + 1
                bloqueo = None
                error = "Correo o contraseña incorrectos."
                if intentos >= MAX_INTENTOS:
                    bloqueo = (ahora + timedelta(minutes=MINUTOS_BLOQUEO)).isoformat()
                    intentos = 0
                    error = f"Cuenta bloqueada por {MINUTOS_BLOQUEO} minutos tras {MAX_INTENTOS} intentos fallidos."
                bd.execute(
                    "UPDATE usuario SET intentos_fallidos = ?, bloqueado_hasta = ? WHERE id = ?",
                    (intentos, bloqueo, fila["id"]),
                )

            else:  # acceso correcto: se limpian los intentos fallidos
                bd.execute(
                    "UPDATE usuario SET intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id = ?",
                    (fila["id"],),
                )

        # El error se lanza fuera del "with" para que el contador de intentos sí se guarde
        if error:
            raise ErrorAcceso(error)

        clase = Administrador if fila["rol"] == "administrador" else Cliente
        return clase(fila["id"], fila["nombre"], fila["rut"], fila["correo"], fila["rol"])

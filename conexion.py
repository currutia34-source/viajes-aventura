"""Conexión a la base de datos. Las credenciales y rutas vienen del archivo .env (RNF-02)."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # lee el archivo .env si existe

CARPETA = Path(__file__).parent


class Conexion:
    """Abre la base de datos y crea las tablas la primera vez."""

    def __init__(self, ruta=None):
        self.ruta = ruta or os.getenv("RUTA_BD", "viajes_aventura.db")

    @contextmanager
    def abrir(self):
        """Uso: with conexion.abrir() as bd: ...
        Si todo sale bien guarda los cambios (commit); si hay un error los deshace (rollback).
        Siempre cierra la conexión al final."""
        bd = sqlite3.connect(self.ruta)
        bd.row_factory = sqlite3.Row          # permite fila["nombre"]
        bd.execute("PRAGMA foreign_keys = ON")
        try:
            yield bd
            bd.commit()
        except Exception:
            bd.rollback()
            raise
        finally:
            bd.close()

    def crear_tablas(self):
        esquema = (CARPETA / "esquema.sql").read_text(encoding="utf-8")
        with self.abrir() as conexion:
            conexion.executescript(esquema)

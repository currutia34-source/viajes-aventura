"""Validación de datos antes de guardarlos (HU-18 / RF-18, RNF-03).

Cada función devuelve el dato limpio o lanza ErrorValidacion con un mensaje claro.
"""
import re
from datetime import date, datetime


class ErrorValidacion(Exception):
    """El usuario ingresó un dato inválido."""


def texto(valor, campo, minimo=2, maximo=100):
    valor = (valor or "").strip()
    if not valor:
        raise ErrorValidacion(f"{campo} es obligatorio.")
    if not minimo <= len(valor) <= maximo:
        raise ErrorValidacion(f"{campo} debe tener entre {minimo} y {maximo} caracteres.")
    return valor


def correo(valor):
    valor = (valor or "").strip().lower()
    if not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", valor):
        raise ErrorValidacion("El correo no tiene un formato válido (ejemplo: nombre@dominio.cl).")
    return valor


def rut(valor):
    """Valida un RUT chileno con su dígito verificador (módulo 11). Devuelve 12345678-5."""
    limpio = (valor or "").replace(".", "").replace("-", "").strip().upper()
    if not re.fullmatch(r"\d{7,8}[0-9K]", limpio):
        raise ErrorValidacion("El RUT debe escribirse como 12345678-5.")
    cuerpo, dv = limpio[:-1], limpio[-1]
    suma, factor = 0, 2
    for digito in reversed(cuerpo):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - suma % 11
    esperado = {11: "0", 10: "K"}.get(resto, str(resto))
    if dv != esperado:
        raise ErrorValidacion("El RUT no es válido (el dígito verificador no coincide).")
    return f"{cuerpo}-{dv}"


def clave(valor):
    """Mínimo 8 caracteres, con al menos una letra y un número."""
    if len(valor or "") < 8 or not re.search(r"[A-Za-z]", valor) or not re.search(r"\d", valor):
        raise ErrorValidacion("La contraseña debe tener al menos 8 caracteres, con letras y números.")
    return valor


def entero_positivo(valor, campo):
    try:
        numero = int(str(valor).strip())
    except ValueError:
        raise ErrorValidacion(f"{campo} debe ser un número entero.") from None
    if numero <= 0:
        raise ErrorValidacion(f"{campo} debe ser mayor que cero.")
    return numero


def fecha(valor, campo):
    """Recibe DD-MM-AAAA y devuelve un objeto date."""
    try:
        return datetime.strptime((valor or "").strip(), "%d-%m-%Y").date()
    except ValueError:
        raise ErrorValidacion(f"{campo} debe tener el formato DD-MM-AAAA y ser una fecha real.") from None


def rango_fechas(inicio, termino):
    if inicio <= date.today():
        raise ErrorValidacion("La fecha de inicio debe ser posterior a hoy.")
    if termino <= inicio:
        raise ErrorValidacion("La fecha de término debe ser posterior a la de inicio.")

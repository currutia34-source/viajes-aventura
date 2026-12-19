"""Validación de datos antes de guardarlos (HU-18 / RF-18).

Cada función recibe el texto que escribió el usuario, lo limpia y lo devuelve
convertido al tipo correcto, o lanza ErrorValidacion con un mensaje que explica
qué corregir. Así ningún dato inválido llega a la base de datos.
"""
import re
from datetime import date, datetime

from errores import ErrorValidacion

# Límites para que un número gigante no provoque un error en la base de datos
# (SQLite guarda enteros de hasta 8 bytes).
COSTO_MAXIMO = 100_000_000      # $100.000.000 por destino
CUPOS_MAXIMOS = 10_000
PASAJEROS_MAXIMOS = 100
CODIGO_MAXIMO = 999_999_999


def _minuscula(campo):
    """'El nombre' -> 'el nombre', para usarlo dentro de una frase."""
    return campo[:1].lower() + campo[1:]


def texto(valor, campo, minimo=2, maximo=100):
    """Texto obligatorio, sin espacios al inicio o al final."""
    valor = (valor or "").strip()
    if not valor:
        raise ErrorValidacion(f"Falta completar {_minuscula(campo)}.")
    if not minimo <= len(valor) <= maximo:
        raise ErrorValidacion(f"El largo de {_minuscula(campo)} debe estar entre "
                              f"{minimo} y {maximo} caracteres.")
    return valor


def correo(valor):
    """Formato nombre@dominio.ext. Se guarda en minúsculas."""
    valor = (valor or "").strip().lower()
    if not valor:
        raise ErrorValidacion("Falta completar el correo.")
    if len(valor) > 120 or not re.fullmatch(
            r"[\w.+-]+@[\w-]+(\.[\w-]+)+", valor):
        raise ErrorValidacion(
            "El correo no tiene un formato válido (ejemplo: nombre@dominio.cl).")
    return valor


def rut(valor):
    """RUT chileno con dígito verificador (módulo 11). Devuelve 12345678-5."""
    limpio = (valor or "").replace(".", "").replace("-", "").strip().upper()
    if not limpio:
        raise ErrorValidacion("Falta completar el RUT.")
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
        raise ErrorValidacion(
            "El RUT no es válido (el dígito verificador no coincide).")
    return f"{cuerpo}-{dv}"


def clave(valor):
    """Entre 8 y 64 caracteres, con al menos una letra y un número.

    bcrypt solo usa los primeros 72 bytes de la contraseña; por eso se limita
    el largo, para que dos claves distintas no terminen siendo la misma.
    """
    valor = valor or ""
    if len(valor) < 8 or not re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]", valor) \
            or not re.search(r"\d", valor):
        raise ErrorValidacion(
            "La contraseña debe tener al menos 8 caracteres, con letras y números.")
    if len(valor) > 64 or len(valor.encode("utf-8")) > 72:
        raise ErrorValidacion("La contraseña no puede tener más de 64 caracteres.")
    if valor != valor.strip():
        raise ErrorValidacion(
            "La contraseña no puede empezar ni terminar con espacios.")
    return valor


def entero(valor, campo, minimo=1, maximo=CODIGO_MAXIMO):
    """Número entero dentro de un rango. Acepta 50.000 o 50000."""
    texto_numero = str(valor if valor is not None else "").strip()
    texto_numero = texto_numero.replace(".", "").replace("$", "")
    if not texto_numero:
        raise ErrorValidacion(f"Falta completar {_minuscula(campo)}.")
    try:
        numero = int(texto_numero)
    except ValueError:
        raise ErrorValidacion(f"{campo} debe ser un número entero.") from None
    if numero < minimo:
        if minimo == 1:
            raise ErrorValidacion(f"{campo} debe ser mayor que cero.")
        raise ErrorValidacion(f"{campo} debe ser al menos {minimo}.")
    if numero > maximo:
        raise ErrorValidacion(f"{campo} no puede ser mayor que {maximo:,}."
                              .replace(",", "."))
    return numero


def codigo(valor, campo="El código"):
    """Código de un destino, paquete o reserva (entero positivo)."""
    return entero(valor, campo)


def fecha(valor, campo):
    """Recibe DD-MM-AAAA y devuelve un objeto date."""
    try:
        return datetime.strptime((valor or "").strip(), "%d-%m-%Y").date()
    except ValueError:
        raise ErrorValidacion(
            f"{campo} debe tener el formato DD-MM-AAAA y ser una fecha real.") from None


def rango_fechas(inicio, termino, hoy=None):
    """El viaje debe empezar después de hoy y terminar después de empezar."""
    hoy = hoy or date.today()
    if inicio <= hoy:
        raise ErrorValidacion("La fecha de inicio debe ser posterior a hoy.")
    if termino <= inicio:
        raise ErrorValidacion(
            "La fecha de término debe ser posterior a la de inicio.")


def lista_codigos(valor, campo="Los códigos de los destinos"):
    """Convierte '1, 3,4' en [1, 3, 4]. No elimina repetidos: eso lo revisa el modelo."""
    partes = [p.strip() for p in (valor or "").split(",") if p.strip()]
    if not partes:
        raise ErrorValidacion(f"Falta completar {_minuscula(campo)}.")
    return [codigo(p, "Cada código de destino") for p in partes]

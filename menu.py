"""Interfaz de consola: menús numerados según el perfil (HU-16, RNF-09).

El menú solo pide datos y muestra resultados; las reglas están en
GestionViajes y Autenticacion. Toda acción pasa por _ejecutar(), que atrapa
cualquier error y muestra un mensaje claro sin cerrar el programa (RNF-08).
"""
from getpass import getpass

import validaciones as v
from errores import ErrorViajesAventura, registrar_error
from modelos import Destino, PaqueteTuristico

ANCHO = 60


def pesos(monto):
    """Formato chileno: 1110000 -> $1.110.000"""
    return f"${monto:,}".replace(",", ".")


class Menu:
    """Muestra los menús y conversa con el usuario."""

    def __init__(self, autenticacion, gestion, entrada=input, pedir_clave=getpass,
                 salida=print):
        self._autenticacion = autenticacion
        self._gestion = gestion
        # Se pueden reemplazar en las pruebas automáticas para simular al usuario.
        self._entrada = entrada
        self._pedir_clave = pedir_clave
        self._salida = salida

    # ================================================================ métodos del UML
    def iniciar(self):
        """Menú de inicio. Termina cuando el usuario elige 0 (Salir)."""
        while True:
            opcion = self.mostrar_acceso()
            if opcion == "1":
                self._ejecutar(self._iniciar_sesion)
            elif opcion == "2":
                self._ejecutar(self._registrarse)
            elif opcion == "0":
                self.mostrar_mensaje("¡Hasta pronto!")
                return
            else:
                self.mostrar_mensaje("Opción no válida. Escribe 1, 2 o 0.", "error")

    def mostrar_acceso(self):
        self._titulo("VIAJES AVENTURA")
        self._salida("1. Iniciar sesión\n2. Registrarme como cliente\n0. Salir")
        return self._pedir("Opción")

    def mostrar_menu_administrador(self):
        """HU-16: el administrador solo ve estas 4 opciones."""
        opciones = {
            "1": ("Gestionar destinos", self._menu_destinos),
            "2": ("Gestionar paquetes", self._menu_paquetes),
            "3": ("Ver reservas de todos los clientes", self._mostrar_reservas),
        }
        self._bucle_menu(opciones)

    def mostrar_menu_cliente(self):
        """HU-16: el cliente solo ve estas 5 opciones."""
        opciones = {
            "1": ("Consultar paquetes disponibles", self._mostrar_paquetes_disponibles),
            "2": ("Reservar un paquete", self._reservar),
            "3": ("Ver mi historial de reservas", self._mostrar_reservas),
            "4": ("Cancelar una reserva", self._cancelar_reserva),
        }
        self._bucle_menu(opciones)

    def mostrar_mensaje(self, texto, tipo="info"):
        prefijos = {"ok": "  [OK] ", "error": "  [ERROR] ", "aviso": "  [AVISO] ",
                    "info": "  "}
        self._salida(prefijos.get(tipo, "  ") + texto)

    def pedir_confirmacion(self, pregunta):
        """Devuelve True solo si el usuario responde s o sí."""
        respuesta = self._pedir(f"{pregunta} (s/n)").lower()
        return respuesta in ("s", "si", "sí")

    # ================================================================ estructura de menús
    def _bucle_menu(self, opciones):
        while self._autenticacion.obtener_usuario_actual() is not None:
            usuario = self._autenticacion.obtener_usuario_actual()
            self._titulo(f"{usuario.nombre} ({usuario.perfil})")
            for tecla, (texto, _) in opciones.items():
                self._salida(f"{tecla}. {texto}")
            self._salida("0. Cerrar sesión")
            opcion = self._pedir("Opción")
            if opcion == "0":
                self._autenticacion.cerrar_sesion()          # HU-17
                self.mostrar_mensaje("Sesión cerrada.", "ok")
            elif opcion in opciones:
                self._ejecutar(opciones[opcion][1])
            else:
                # Un número que no está en el menú no da acceso a nada (HU-16).
                self.mostrar_mensaje("Opción no válida.", "error")

    def _submenu(self, titulo, opciones):
        while True:
            self._titulo(titulo)
            for tecla, (texto, _) in opciones.items():
                self._salida(f"{tecla}. {texto}")
            self._salida("0. Volver")
            opcion = self._pedir("Opción")
            if opcion == "0":
                return
            if opcion in opciones:
                self._ejecutar(opciones[opcion][1])
            else:
                self.mostrar_mensaje("Opción no válida.", "error")

    def _menu_destinos(self):
        self._submenu("Gestionar destinos", {
            "1": ("Registrar destino", self._registrar_destino),
            "2": ("Ver destinos", self._mostrar_destinos),
            "3": ("Modificar destino", self._modificar_destino),
            "4": ("Eliminar destino", self._eliminar_destino),
        })

    def _menu_paquetes(self):
        self._submenu("Gestionar paquetes", {
            "1": ("Crear paquete", self._crear_paquete),
            "2": ("Ver paquetes", self._mostrar_paquetes),
            "3": ("Modificar paquete", self._modificar_paquete),
            "4": ("Eliminar paquete", self._eliminar_paquete),
        })

    # ================================================================ ejecución segura
    def _ejecutar(self, accion, *args):
        """Ejecuta una acción y muestra cualquier error sin que el programa se caiga.

        Devuelve el resultado de la acción, o None si hubo un error.
        """
        try:
            return accion(*args)
        except ErrorViajesAventura as error:   # validación, negocio, acceso o base de datos
            self.mostrar_mensaje(str(error), "error")
        except KeyboardInterrupt:
            self._salida("")
            self.mostrar_mensaje("Operación cancelada (Ctrl+C). No se guardó nada.", "aviso")
        except EOFError:
            raise                              # no hay más entrada: se cierra el programa
        except Exception:
            # Error no previsto: el detalle va a errores.log, el usuario sigue trabajando.
            registrar_error("Error inesperado en el menú")
            self.mostrar_mensaje("Ocurrió un error inesperado y la operación no se completó. "
                                 "El programa sigue funcionando.", "error")
        return None

    # ================================================================ acceso
    def _iniciar_sesion(self):
        correo = self._pedir("Correo")
        clave = self._pedir_clave("  Contraseña: ")
        usuario = self._autenticacion.iniciar_sesion(correo, clave)
        self.mostrar_mensaje(f"Bienvenido/a, {usuario.nombre}.", "ok")
        try:
            if usuario.es_administrador():
                self.mostrar_menu_administrador()
            else:
                self.mostrar_menu_cliente()
        finally:
            # Pase lo que pase (incluso Ctrl+C), la sesión no queda abierta.
            self._autenticacion.cerrar_sesion()

    def _registrarse(self):
        self._titulo("Crear cuenta de cliente")
        nombre = self._pedir("Nombre")
        rut = self._pedir("RUT (ej: 12345678-5)")
        correo = self._pedir("Correo")
        clave = self._pedir_clave("  Contraseña (8 a 64 caracteres, con letras y números): ")
        if self._pedir_clave("  Repite la contraseña: ") != clave:
            self.mostrar_mensaje("Las contraseñas no coinciden. No se creó la cuenta.", "error")
            return
        self._autenticacion.registrar(nombre, rut, correo, clave)
        self.mostrar_mensaje("Cuenta creada con éxito. Ya puedes iniciar sesión.", "ok")

    # ================================================================ destinos
    def _mostrar_destinos(self):
        destinos = self._gestion.listar_destinos()
        if not destinos:
            self.mostrar_mensaje("No hay destinos registrados.")
            return destinos
        for d in destinos:
            self._salida(f"  [{d.codigo}] {d.nombre} - {pesos(d.costo)}")
            self._salida(f"       {d.descripcion} | Actividades: {d.actividades}")
        return destinos

    def _registrar_destino(self):
        destino = Destino(None, self._pedir("Nombre"), self._pedir("Descripción"),
                          self._pedir("Actividades"), self._pedir("Costo en pesos"))
        self._gestion.registrar_destino(destino)
        self.mostrar_mensaje(f"Destino registrado con el código {destino.codigo}.", "ok")

    def _modificar_destino(self):
        if not self._mostrar_destinos():
            return
        codigo = self._pedir("Código del destino a modificar")
        self.mostrar_mensaje("Deja un campo en blanco para mantener su valor actual.")
        datos = Destino(None, self._pedir("Nuevo nombre"), self._pedir("Nueva descripción"),
                        self._pedir("Nuevas actividades"), self._pedir("Nuevo costo"))
        destino = self._gestion.modificar_destino(codigo, datos)
        self.mostrar_mensaje(f"Destino {destino.codigo} modificado.", "ok")

    def _eliminar_destino(self):
        if not self._mostrar_destinos():
            return
        codigo = self._pedir("Código del destino a eliminar")
        confirmado = self.pedir_confirmacion("¿Seguro que quieres eliminarlo?")
        if self._gestion.eliminar_destino(codigo, confirmado):
            self.mostrar_mensaje("Destino eliminado.", "ok")
        else:
            self.mostrar_mensaje("Eliminación cancelada. No se cambió nada.", "aviso")

    # ================================================================ paquetes
    def _imprimir_paquetes(self, paquetes, mensaje_vacio):
        if not paquetes:
            self.mostrar_mensaje(mensaje_vacio)
            return paquetes
        for p in paquetes:
            nombres = ", ".join(d.nombre for d in p.destinos)
            self._salida(f"  [{p.codigo}] {p.nombre}: {nombres}")
            self._salida(f"       {p.fecha_inicio:%d-%m-%Y} al {p.fecha_termino:%d-%m-%Y} | "
                         f"{pesos(p.calcular_costo())} por persona | "
                         f"cupos disponibles: {p.cupos_disponibles}")
        return paquetes

    def _mostrar_paquetes(self):
        return self._imprimir_paquetes(self._gestion.listar_paquetes(),
                                       "No hay paquetes registrados.")

    def _mostrar_paquetes_disponibles(self):
        return self._imprimir_paquetes(self._gestion.consultar_paquetes_disponibles(),
                                       "No hay paquetes disponibles.")

    def _pedir_fecha(self, mensaje, obligatoria=True):
        texto = self._pedir(f"{mensaje} (DD-MM-AAAA)")
        if not texto and not obligatoria:
            return None
        return v.fecha(texto, "La " + mensaje[:1].lower() + mensaje[1:])

    def _crear_paquete(self):
        if not self._mostrar_destinos():
            return
        nombre = self._pedir("Nombre del paquete")
        codigos = v.lista_codigos(
            self._pedir("Códigos de los destinos, separados por coma (ej: 1,3)"))
        inicio = self._pedir_fecha("Fecha de inicio")
        termino = self._pedir_fecha("Fecha de término")
        cupos = self._pedir("Cupos")
        paquete = PaqueteTuristico(None, nombre, inicio, termino, cupos, codigos)
        self._gestion.crear_paquete(paquete)
        self.mostrar_mensaje(f"Paquete creado con el código {paquete.codigo}. Costo por persona "
                             f"(suma de sus destinos): {pesos(paquete.calcular_costo())}.", "ok")

    def _modificar_paquete(self):
        if not self._mostrar_paquetes():
            return
        codigo = self._pedir("Código del paquete a modificar")
        self.mostrar_mensaje("Deja un campo en blanco para mantener su valor actual.")
        nombre = self._pedir("Nuevo nombre")
        codigos_texto = self._pedir("Nuevos códigos de destinos, separados por coma")
        codigos = v.lista_codigos(codigos_texto) if codigos_texto else None
        inicio = self._pedir_fecha("Nueva fecha de inicio", obligatoria=False)
        termino = self._pedir_fecha("Nueva fecha de término", obligatoria=False)
        cupos = self._pedir("Cupos disponibles")
        datos = PaqueteTuristico(None, nombre, inicio, termino, cupos, codigos)
        paquete = self._gestion.modificar_paquete(codigo, datos)
        self.mostrar_mensaje(f"Paquete {paquete.codigo} modificado. Costo por persona: "
                             f"{pesos(paquete.calcular_costo())}.", "ok")

    def _eliminar_paquete(self):
        if not self._mostrar_paquetes():
            return
        codigo = self._pedir("Código del paquete a eliminar")
        confirmado = self.pedir_confirmacion("¿Seguro que quieres eliminarlo?")
        if self._gestion.eliminar_paquete(codigo, confirmado):
            self.mostrar_mensaje("Paquete eliminado.", "ok")
        else:
            self.mostrar_mensaje("Eliminación cancelada. No se cambió nada.", "aviso")

    # ================================================================ reservas
    def _reservar(self):
        if not self._mostrar_paquetes_disponibles():
            return
        codigo = self._pedir("Código del paquete")
        pasajeros = self._pedir("Cantidad de pasajeros")
        reserva = self._gestion.reservar(codigo, pasajeros)
        self.mostrar_mensaje(
            f"Reserva {reserva.codigo} guardada ({reserva.estado}): {reserva.paquete.nombre}, "
            f"{reserva.cantidad_pasajeros} pasajero(s), total {pesos(reserva.monto_total)}.", "ok")

    def _mostrar_reservas(self):
        reservas = self._gestion.consultar_reservas()
        es_admin = self._autenticacion.obtener_usuario_actual().es_administrador()
        if not reservas:
            self.mostrar_mensaje("No hay reservas registradas." if es_admin
                                 else "No tienes reservas registradas.")
            return reservas
        for r in reservas:
            cliente = f"{r.cliente.nombre} (RUT {r.cliente.rut}) | " if es_admin else ""
            self._salida(f"  [{r.codigo}] {cliente}{r.paquete.nombre} | "
                         f"{r.fecha:%d-%m-%Y %H:%M} | {r.cantidad_pasajeros} pasajero(s) | "
                         f"{pesos(r.monto_total)} | {r.estado}")
        return reservas

    def _cancelar_reserva(self):
        if not self._mostrar_reservas():
            return
        codigo = self._pedir("Código de la reserva a cancelar")
        if not self.pedir_confirmacion("¿Seguro que quieres cancelarla?"):
            self.mostrar_mensaje("No se canceló la reserva.", "aviso")
            return
        reserva = self._gestion.cancelar_reserva(codigo)
        self.mostrar_mensaje(
            f"Reserva {reserva.codigo} cancelada. Los cupos quedaron libres.", "ok")

    # ================================================================ utilidades
    def _pedir(self, mensaje):
        return self._entrada(f"  {mensaje}: ").strip()

    def _titulo(self, texto):
        self._salida("\n" + "=" * ANCHO)
        self._salida(f" {texto}")
        self._salida("=" * ANCHO)

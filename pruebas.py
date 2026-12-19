"""Pruebas automáticas de Viajes Aventura (plan de pruebas de José Castro).

Ejecutar con:  python -m unittest pruebas -v

Cada prueba usa una base de datos temporal, así que no toca la base real.
Están agrupadas por historia de usuario (HU) y por tipo de error (RNF-08).
"""
import io
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from datetime import date, timedelta
from pathlib import Path

from autenticacion import Autenticacion
from base_datos import BaseDatos
from errores import (ErrorAcceso, ErrorBaseDatos, ErrorConfiguracion, ErrorNegocio,
                     ErrorValidacion)
from gestion_viajes import GestionViajes
from menu import Menu
from modelos import Administrador, Cliente, Destino, PaqueteTuristico, Usuario

CLAVE = "Segura2026"
CLAVE_ADMIN = "AdminSegura2026"
CARPETA = Path(__file__).resolve().parent


def en_dias(dias):
    return date.today() + timedelta(days=dias)


class BaseDePrueba(unittest.TestCase):
    """Crea una base temporal con 1 administrador, 2 clientes, 3 destinos y 1 paquete."""

    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = os.path.join(self.carpeta.name, "prueba.db")
        os.environ.update({"ADMIN_CORREO": "admin@va.cl", "ADMIN_CLAVE": CLAVE_ADMIN,
                           "ADMIN_RUT": "11111111-1", "MAX_INTENTOS": "3",
                           "MINUTOS_BLOQUEO": "5",
                           "RUTA_LOG": os.path.join(self.carpeta.name, "errores.log")})
        self.base = BaseDatos(self.ruta, ruta_env=os.path.join(self.carpeta.name, "no.env"))
        self.base.inicializar()
        self.auth = Autenticacion(self.base)
        self.assertIsNone(self.auth.asegurar_administrador())
        self.gestion = GestionViajes(self.base, self.auth)
        self.auth.registrar("Ana Pérez", "12345678-5", "ana@correo.cl", CLAVE)
        self.auth.registrar("Luis Soto", "9876543-3", "luis@correo.cl", CLAVE)
        self.entrar_admin()
        self.d1 = self.gestion.registrar_destino(Destino(None, "Pucón", "Lagos", "Rafting", 50000))
        self.d2 = self.gestion.registrar_destino(
            Destino(None, "Atacama", "Desierto", "Géiseres", 40000))
        self.d3 = self.gestion.registrar_destino(
            Destino(None, "Elqui", "Valle", "Estrellas", 30000))
        self.p1 = self.gestion.crear_paquete(PaqueteTuristico(
            None, "Sur y Norte", en_dias(10), en_dias(15), 10, [self.d1.codigo, self.d2.codigo]))
        self.auth.cerrar_sesion()

    def tearDown(self):
        self.carpeta.cleanup()

    def entrar_admin(self):
        return self.auth.iniciar_sesion("admin@va.cl", CLAVE_ADMIN)

    def entrar(self, correo="ana@correo.cl"):
        self.auth.cerrar_sesion()
        return self.auth.iniciar_sesion(correo, CLAVE)


# ======================================================================= etapa 1
class PruebasCuentasYSeguridad(BaseDePrueba):
    # ---------- HU-10 Registrarse
    def test_hu10_registro_correcto_queda_como_cliente(self):
        cliente = self.auth.registrar("Pedro", "7654321-6", "pedro@correo.cl", CLAVE)
        self.assertIsInstance(cliente, Cliente)
        self.assertIsNotNone(cliente.id)

    def test_hu10_campo_vacio(self):
        with self.assertRaisesRegex(ErrorValidacion, "Falta completar"):
            self.auth.registrar("", "7654321-6", "pedro@correo.cl", CLAVE)

    def test_hu10_rut_con_digito_verificador_incorrecto(self):
        with self.assertRaisesRegex(ErrorValidacion, "dígito verificador"):
            self.auth.registrar("Pedro", "12345678-9", "pedro@correo.cl", CLAVE)

    def test_hu10_correo_sin_arroba(self):
        with self.assertRaises(ErrorValidacion):
            self.auth.registrar("Pedro", "7654321-6", "pedro-correo.cl", CLAVE)

    def test_hu10_correo_o_rut_repetido(self):
        with self.assertRaisesRegex(ErrorValidacion, "Ya existe"):
            self.auth.registrar("Otra Ana", "7654321-6", "ana@correo.cl", CLAVE)
        with self.assertRaisesRegex(ErrorValidacion, "Ya existe"):
            self.auth.registrar("Otra Ana", "12.345.678-5", "otra@correo.cl", CLAVE)

    def test_hu10_clave_debil_o_demasiado_larga(self):
        with self.assertRaises(ErrorValidacion):
            self.auth.registrar("Pedro", "7654321-6", "pedro@correo.cl", "1234")
        with self.assertRaisesRegex(ErrorValidacion, "64"):
            self.auth.registrar("Pedro", "7654321-6", "pedro@correo.cl", "a1" * 40)

    def test_rnf01_clave_guardada_como_hash_bcrypt(self):
        with closing(sqlite3.connect(self.ruta)) as bd, bd:
            guardada = bd.execute(
                "SELECT clave_hash FROM usuarios WHERE correo = 'ana@correo.cl'").fetchone()[0]
        self.assertNotEqual(guardada, CLAVE)
        self.assertTrue(guardada.startswith("$2b$12$"))  # formato bcrypt, costo 12

    # ---------- HU-15a / HU-15b Iniciar sesión y bloqueo (RNF-05)
    def test_hu15a_cliente_entra_a_su_perfil(self):
        self.assertIsInstance(self.entrar(), Cliente)

    def test_hu15b_admin_existe_al_iniciar_y_no_se_registra(self):
        self.assertIsInstance(self.entrar_admin(), Administrador)
        with closing(sqlite3.connect(self.ruta)) as bd, bd:
            admins = bd.execute(
                "SELECT COUNT(*) FROM usuarios WHERE perfil = 'administrador'").fetchone()[0]
        self.assertEqual(admins, 1)
        self.assertIsNone(self.auth.asegurar_administrador())   # no crea un segundo admin

    def test_hu15_campos_vacios(self):
        with self.assertRaisesRegex(ErrorAcceso, "Debes ingresar"):
            self.auth.iniciar_sesion("", CLAVE)
        with self.assertRaisesRegex(ErrorAcceso, "Debes ingresar"):
            self.auth.iniciar_sesion("ana@correo.cl", "")

    def test_hu15_mismo_mensaje_si_falla_correo_o_clave(self):
        with self.assertRaises(ErrorAcceso) as clave_mala:
            self.auth.iniciar_sesion("ana@correo.cl", "OtraClave1")
        with self.assertRaises(ErrorAcceso) as correo_malo:
            self.auth.iniciar_sesion("nadie@correo.cl", CLAVE)
        self.assertEqual(str(clave_mala.exception), str(correo_malo.exception))

    def test_rnf05_bloqueo_tras_3_intentos(self):
        for _ in range(2):
            with self.assertRaisesRegex(ErrorAcceso, "incorrectos"):
                self.auth.iniciar_sesion("ana@correo.cl", "Mala12345")
        with self.assertRaisesRegex(ErrorAcceso, "bloqueada"):
            self.auth.iniciar_sesion("ana@correo.cl", "Mala12345")
        with self.assertRaisesRegex(ErrorAcceso, "bloqueada"):   # ni con la clave correcta
            self.auth.iniciar_sesion("ana@correo.cl", CLAVE)

    def test_rnf03_inyeccion_sql_en_el_login(self):
        with self.assertRaises(ErrorAcceso):
            self.auth.iniciar_sesion("' OR '1'='1", "' OR '1'='1")

    def test_rnf03_inyeccion_sql_se_guarda_como_texto(self):
        self.entrar_admin()
        texto = "x'); DROP TABLE usuarios; --"
        self.gestion.registrar_destino(Destino(None, texto, "desc", "act", 1000))
        self.assertIn(texto, [d.nombre for d in self.gestion.listar_destinos()])
        with closing(sqlite3.connect(self.ruta)) as bd, bd:
            self.assertEqual(bd.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0], 3)

    # ---------- HU-16 Acceso por perfil y HU-17 Cerrar sesión
    def test_hu16_cliente_no_puede_gestionar_destinos_ni_paquetes(self):
        self.entrar()
        with self.assertRaisesRegex(ErrorNegocio, "permiso"):
            self.gestion.registrar_destino(Destino(None, "Hack", "d", "a", 1000))
        with self.assertRaisesRegex(ErrorNegocio, "permiso"):
            self.gestion.eliminar_paquete(self.p1.codigo, True)

    def test_hu16_admin_no_reserva(self):
        self.entrar_admin()
        with self.assertRaisesRegex(ErrorNegocio, "permiso"):
            self.gestion.reservar(self.p1.codigo, 1)

    def test_hu16_polimorfismo_de_permisos(self):
        admin = Usuario.crear("administrador", 1, "A", "11111111-1", "a@a.cl")
        cliente = Usuario.crear("cliente", 2, "B", "12345678-5", "b@b.cl")
        self.assertTrue(admin.tiene_permiso("gestionar_destinos"))
        self.assertFalse(cliente.tiene_permiso("gestionar_destinos"))
        self.assertTrue(cliente.tiene_permiso("reservar"))
        with self.assertRaises(TypeError):     # Usuario es abstracta
            Usuario(3, "C", "1-9", "c@c.cl")

    def test_hu17_sin_sesion_no_hay_acceso(self):
        self.entrar()
        self.auth.cerrar_sesion()
        with self.assertRaisesRegex(ErrorAcceso, "iniciar sesión"):
            self.gestion.consultar_reservas()


# ======================================================================= etapa 2
class PruebasDestinosYPaquetes(BaseDePrueba):
    def setUp(self):
        super().setUp()
        self.entrar_admin()

    def test_hu01_codigo_automatico_y_persistencia(self):
        nuevo = self.gestion.registrar_destino(Destino(None, "Chiloé", "Isla", "Palafitos", 70000))
        self.assertIsNotNone(nuevo.codigo)
        otra_base = BaseDatos(self.ruta, ruta_env="no.env")     # "cerrar y volver a abrir"
        self.assertEqual(otra_base.buscar_destino(nuevo.codigo).nombre, "Chiloé")

    def test_hu01_hu18_nombre_vacio_costo_cero_o_texto(self):
        for costo, nombre in ((0, "Gratis"), ("abc", "Texto"), (-5, "Negativo"),
                              (10 ** 12, "Gigante"), (1000, "   ")):
            with self.assertRaises(ErrorValidacion):
                self.gestion.registrar_destino(Destino(None, nombre, "d", "a", costo))

    def test_hu04_lista_vacia_y_destino_eliminado_no_aparece(self):
        self.gestion.eliminar_destino(self.d3.codigo, True)
        self.assertNotIn(self.d3.codigo, [d.codigo for d in self.gestion.listar_destinos()])

    def test_hu02_modificar_mantiene_codigo_y_campos_vacios(self):
        datos = Destino(None, "", "", "Rafting y kayak", "60.000")
        cambiado = self.gestion.modificar_destino(self.d1.codigo, datos)
        self.assertEqual(cambiado.codigo, self.d1.codigo)
        self.assertEqual(cambiado.nombre, "Pucón")
        self.assertEqual(cambiado.costo, 60000)

    def test_hu02_codigo_inexistente(self):
        with self.assertRaisesRegex(ErrorNegocio, "No existe"):
            self.gestion.modificar_destino(999, Destino(None, "X", "d", "a", 1))

    def test_hu05_al_menos_dos_destinos_distintos_y_existentes(self):
        casos = ([self.d1.codigo], [self.d1.codigo, self.d1.codigo])
        for codigos in casos:
            with self.assertRaises(ErrorValidacion):
                self.gestion.crear_paquete(PaqueteTuristico(
                    None, "Mal", en_dias(5), en_dias(8), 3, codigos))
        with self.assertRaisesRegex(ErrorNegocio, "No existe"):
            self.gestion.crear_paquete(PaqueteTuristico(
                None, "Mal", en_dias(5), en_dias(8), 3, [self.d1.codigo, 999]))

    def test_hu07_costo_es_la_suma_y_se_actualiza(self):
        self.assertEqual(self.gestion.listar_paquetes()[0].calcular_costo(), 90000)
        self.gestion.modificar_destino(self.d1.codigo, Destino(None, "", "", "", 70000))
        self.assertEqual(self.gestion.listar_paquetes()[0].calcular_costo(), 110000)

    def test_hu06_hu18_fechas_y_cupos(self):
        casos = ((en_dias(10), en_dias(5), 3),      # término antes del inicio
                 (en_dias(-1), en_dias(5), 3),      # inicio en el pasado
                 (en_dias(5), en_dias(8), 0))       # cupos en cero
        for inicio, termino, cupos in casos:
            with self.assertRaises(ErrorValidacion):
                self.gestion.crear_paquete(PaqueteTuristico(
                    None, "Mal", inicio, termino, cupos, [self.d1.codigo, self.d2.codigo]))

    def test_hu09_modificar_paquete_recalcula_costo(self):
        datos = PaqueteTuristico(None, "Tres destinos", None, None, "",
                                 [self.d1.codigo, self.d2.codigo, self.d3.codigo])
        paquete = self.gestion.modificar_paquete(self.p1.codigo, datos)
        self.assertEqual(paquete.calcular_costo(), 120000)
        self.assertEqual(paquete.cupos_disponibles, 10)

    def test_eliminar_requiere_confirmacion(self):
        self.assertFalse(self.gestion.eliminar_destino(self.d3.codigo, False))
        self.assertIn(self.d3.codigo, [d.codigo for d in self.gestion.listar_destinos()])


# ======================================================================= etapas 3 y 4
class PruebasReservas(BaseDePrueba):
    def test_hu08_solo_paquetes_disponibles(self):
        self.entrar_admin()
        self.gestion.crear_paquete(PaqueteTuristico(
            None, "Lleno", en_dias(20), en_dias(25), 1, [self.d2.codigo, self.d3.codigo]))
        self.entrar()
        self.gestion.reservar(self.gestion.consultar_paquetes_disponibles()[1].codigo, 1)
        nombres = [p.nombre for p in self.gestion.consultar_paquetes_disponibles()]
        self.assertEqual(nombres, ["Sur y Norte"])

    def test_hu11_hu12_reserva_descuenta_cupos_y_calcula_monto(self):
        self.entrar()
        reserva = self.gestion.reservar(self.p1.codigo, 3)
        self.assertEqual(reserva.monto_total, 270000)          # 90.000 x 3
        self.assertEqual(reserva.estado, "vigente")
        self.assertEqual(self.base.buscar_paquete(self.p1.codigo).cupos_disponibles, 7)

    def test_hu11_pasajeros_invalidos_o_sin_cupos(self):
        self.entrar()
        for pasajeros in (0, "dos", 11):
            with self.assertRaises((ErrorValidacion, ErrorNegocio)):
                self.gestion.reservar(self.p1.codigo, pasajeros)
        self.assertEqual(self.base.buscar_paquete(self.p1.codigo).cupos_disponibles, 10)

    def test_hu12_monto_no_cambia_si_cambia_el_precio(self):
        self.entrar()
        self.gestion.reservar(self.p1.codigo, 1)
        self.entrar_admin()
        self.gestion.modificar_destino(self.d1.codigo, Destino(None, "", "", "", 99000))
        self.assertEqual(self.gestion.consultar_reservas()[0].monto_total, 90000)

    def test_hu13_cliente_solo_ve_sus_reservas_y_admin_todas_con_rut(self):
        self.entrar()
        self.gestion.reservar(self.p1.codigo, 1)
        self.entrar("luis@correo.cl")
        self.gestion.reservar(self.p1.codigo, 1)
        self.assertEqual(len(self.gestion.consultar_reservas()), 1)
        self.entrar_admin()
        todas = self.gestion.consultar_reservas()
        self.assertEqual(len(todas), 2)
        self.assertEqual(todas[0].cliente.rut, "12345678-5")

    def test_hu14_cancelar_libera_cupos_y_queda_en_historial(self):
        self.entrar()
        reserva = self.gestion.reservar(self.p1.codigo, 3)
        self.gestion.cancelar_reserva(reserva.codigo)
        self.assertEqual(self.base.buscar_paquete(self.p1.codigo).cupos_disponibles, 10)
        self.assertEqual(self.gestion.consultar_reservas()[0].estado, "cancelada")
        with self.assertRaisesRegex(ErrorNegocio, "ya está cancelada"):
            self.gestion.cancelar_reserva(reserva.codigo)

    def test_hu14_no_cancelar_reserva_ajena(self):
        self.entrar()
        reserva = self.gestion.reservar(self.p1.codigo, 1)
        self.entrar("luis@correo.cl")
        with self.assertRaisesRegex(ErrorNegocio, "No tienes"):
            self.gestion.cancelar_reserva(reserva.codigo)

    def test_hu03_hu09_no_eliminar_con_reservas_vigentes(self):
        self.entrar()
        self.gestion.reservar(self.p1.codigo, 1)
        self.entrar_admin()
        with self.assertRaisesRegex(ErrorNegocio, "Sur y Norte"):   # informa el paquete
            self.gestion.eliminar_destino(self.d1.codigo, True)
        with self.assertRaisesRegex(ErrorNegocio, "reserva"):
            self.gestion.eliminar_paquete(self.p1.codigo, True)

    def test_sobreventa_imposible_si_los_cupos_cambian(self):
        """Si otro cliente toma los cupos entre la consulta y el guardado, no se sobrevende."""
        self.entrar()
        with closing(sqlite3.connect(self.ruta)) as bd, bd:      # simula a otro cliente
            bd.execute("UPDATE paquetes SET cupos_disponibles = 1")
        with self.assertRaises(ErrorNegocio):
            self.gestion.reservar(self.p1.codigo, 2)
        with closing(sqlite3.connect(self.ruta)) as bd, bd:
            self.assertEqual(bd.execute("SELECT COUNT(*) FROM reservas").fetchone()[0], 0)


# ======================================================================= errores (RNF-08)
class PruebasErroresDeBaseDeDatos(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        os.environ["RUTA_LOG"] = os.path.join(self.carpeta.name, "errores.log")

    def tearDown(self):
        self.carpeta.cleanup()

    def base(self, nombre="x.db", **kwargs):
        return BaseDatos(os.path.join(self.carpeta.name, nombre),
                         ruta_env=os.path.join(self.carpeta.name, "no.env"), **kwargs)

    def test_carpeta_inexistente_no_podemos_acceder(self):
        base = BaseDatos(os.path.join(self.carpeta.name, "no_existe", "x.db"), ruta_env="no.env")
        with self.assertRaisesRegex(ErrorBaseDatos, "no podemos acceder al sistema"):
            base.inicializar()

    def test_archivo_danado(self):
        Path(self.carpeta.name, "x.db").write_bytes(b"esto no es una base de datos" * 100)
        with self.assertRaisesRegex(ErrorBaseDatos, "dañado"):
            self.base().inicializar()

    def test_base_ocupada_por_otro_programa(self):
        base = self.base(espera_segundos=0.1)
        base.inicializar()
        otro = sqlite3.connect(os.path.join(self.carpeta.name, "x.db"))
        otro.execute("BEGIN EXCLUSIVE")              # como DB Browser con cambios sin guardar
        try:
            with self.assertRaisesRegex(ErrorBaseDatos, "ocupada"):
                base.listar_destinos()
        finally:
            otro.rollback()
            otro.close()

    def test_base_de_version_anterior(self):
        with closing(sqlite3.connect(os.path.join(self.carpeta.name, "x.db"))) as bd, bd:
            bd.execute("CREATE TABLE usuario (id INTEGER)")
        with self.assertRaisesRegex(ErrorBaseDatos, "versión anterior"):
            self.base().inicializar()

    def test_falta_esquema_sql(self):
        base = self.base(ruta_esquema=os.path.join(self.carpeta.name, "no.sql"))
        with self.assertRaisesRegex(ErrorConfiguracion, "esquema.sql"):
            base.inicializar()

    def test_tabla_borrada_a_mano(self):
        base = self.base()
        base.inicializar()
        with closing(sqlite3.connect(os.path.join(self.carpeta.name, "x.db"))) as bd, bd:
            bd.execute("DROP TABLE destinos")
        with self.assertRaisesRegex(ErrorBaseDatos, "faltan tablas"):
            base.inicializar()

    def test_fecha_editada_a_mano_con_formato_malo(self):
        base = self.base()
        base.inicializar()
        with closing(sqlite3.connect(os.path.join(self.carpeta.name, "x.db"))) as bd, bd:
            bd.execute("INSERT INTO paquetes (nombre, fecha_inicio, fecha_termino,"
                       " cupos_disponibles) VALUES ('P', '31/12/2027', '31/13/2027', 5)")
        with self.assertRaisesRegex(ErrorBaseDatos, "formato inválido"):
            base.listar_paquetes()

    def test_env_con_valores_invalidos_usa_valores_por_defecto(self):
        ruta_env = Path(self.carpeta.name, ".env")
        ruta_env.write_text("MAX_INTENTOS=abc\n", encoding="utf-8")
        anterior = os.environ.pop("MAX_INTENTOS", None)
        try:
            base = BaseDatos(os.path.join(self.carpeta.name, "x.db"), ruta_env=ruta_env)
            self.assertEqual(base.configuracion["max_intentos"], 3)
            self.assertTrue(any("MAX_INTENTOS" in aviso for aviso in base.avisos))
        finally:
            if anterior is not None:
                os.environ["MAX_INTENTOS"] = anterior

    def test_sin_archivo_env_avisa(self):
        self.assertTrue(any(".env" in aviso for aviso in self.base().avisos))

    def test_el_detalle_tecnico_va_al_registro(self):
        Path(self.carpeta.name, "x.db").write_bytes(b"basura" * 200)
        with self.assertRaises(ErrorBaseDatos):
            self.base().inicializar()
        self.assertIn("not a database",
                      Path(os.environ["RUTA_LOG"]).read_text(encoding="utf-8"))


# ======================================================================= menú (interfaz)
class PruebasMenu(BaseDePrueba):
    def correr(self, respuestas, claves):
        respuestas, claves, salida = iter(respuestas), iter(claves), []
        menu = Menu(self.auth, self.gestion,
                    entrada=lambda _: next(respuestas),
                    pedir_clave=lambda _: next(claves),
                    salida=lambda texto="": salida.append(str(texto)))
        menu.iniciar()
        return "\n".join(salida)

    def test_hu16_menu_admin_muestra_solo_sus_opciones(self):
        texto = self.correr(["1", "admin@va.cl", "0", "0"], [CLAVE_ADMIN])
        self.assertIn("1. Gestionar destinos\n2. Gestionar paquetes\n"
                      "3. Ver reservas de todos los clientes\n0. Cerrar sesión", texto)

    def test_hu16_cliente_no_entra_a_opciones_ocultas(self):
        texto = self.correr(["1", "ana@correo.cl", "9", "5", "0", "0"], [CLAVE])
        self.assertEqual(texto.count("Opción no válida"), 2)
        self.assertNotIn("Gestionar destinos", texto)

    def test_hu13a_mensaje_sin_reservas(self):
        texto = self.correr(["1", "ana@correo.cl", "3", "0", "0"], [CLAVE])
        self.assertIn("No tienes reservas registradas.", texto)

    def test_dato_invalido_no_cierra_el_programa(self):
        texto = self.correr(["1", "ana@correo.cl", "2", "abc", "2", "3", "0", "0"], [CLAVE])
        self.assertIn("[ERROR]", texto)
        self.assertIn("Sesión cerrada", texto)

    def test_error_inesperado_no_cierra_el_programa(self):
        def falla():
            raise RuntimeError("falla simulada")
        self.gestion.consultar_paquetes_disponibles = falla
        texto = self.correr(["1", "ana@correo.cl", "1", "0", "0"], [CLAVE])
        self.assertIn("error inesperado", texto)
        self.assertIn("Sesión cerrada", texto)

    def test_ctrl_c_en_una_operacion_vuelve_al_menu(self):
        respuestas = iter(["1", "ana@correo.cl", "2", KeyboardInterrupt, "0", "0"])

        def entrada(_):
            valor = next(respuestas)
            if valor is KeyboardInterrupt:
                raise KeyboardInterrupt
            return valor
        salida = []
        Menu(self.auth, self.gestion, entrada=entrada, pedir_clave=lambda _: CLAVE,
             salida=lambda texto="": salida.append(str(texto))).iniciar()
        self.assertIn("Operación cancelada", "\n".join(salida))

    def test_registro_con_claves_distintas(self):
        texto = self.correr(["2", "Pedro", "7654321-6", "pedro@correo.cl", "0"],
                            [CLAVE, "OtraClave2"])
        self.assertIn("no coinciden", texto)


# ======================================================================= programa completo
class PruebasProgramaCompleto(unittest.TestCase):
    """Ejecuta main.py como lo haría un usuario, escribiendo en el teclado."""

    def ejecutar(self, entrada, **variables):
        entorno = dict(os.environ, **variables)
        return subprocess.run([sys.executable, str(CARPETA / "main.py")], input=entrada,
                              capture_output=True, text=True, env=entorno, timeout=60,
                              encoding="utf-8")

    def test_carpeta_de_la_base_inexistente_muestra_mensaje_y_no_se_cae(self):
        with tempfile.TemporaryDirectory() as carpeta:
            r = self.ejecutar("0\n", RUTA_BD=os.path.join(carpeta, "no", "x.db"),
                              RUTA_LOG=os.path.join(carpeta, "e.log"))
        self.assertIn("no podemos acceder al sistema", r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_entrada_cerrada_cierra_ordenadamente(self):
        with tempfile.TemporaryDirectory() as carpeta:
            r = self.ejecutar("1\n", RUTA_BD=os.path.join(carpeta, "x.db"),
                              RUTA_LOG=os.path.join(carpeta, "e.log"),
                              ADMIN_CORREO="admin@va.cl", ADMIN_CLAVE=CLAVE_ADMIN)
        self.assertIn("Programa cerrado", r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_falta_libreria(self):
        import main
        guardado = sys.modules.get("bcrypt")
        sys.modules["bcrypt"] = None                 # simula bcrypt sin instalar
        try:
            with redirect_stdout(io.StringIO()) as salida:
                self.assertFalse(main.verificar_librerias())
            self.assertIn("pip install -r requirements.txt", salida.getvalue())
        finally:
            sys.modules["bcrypt"] = guardado


if __name__ == "__main__":
    unittest.main()

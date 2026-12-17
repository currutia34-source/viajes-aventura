"""Pruebas automáticas de Viajes Aventura (para el plan de pruebas de José).

Ejecutar con:  python -m unittest pruebas -v
Usan una base de datos temporal, así que no tocan la base real.
"""
import os
import tempfile
import unittest
from datetime import date, timedelta

from conexion import Conexion
from operaciones import Destinos, ErrorNegocio, Paquetes, Reservas
from seguridad import Autenticacion, ErrorAcceso
from validaciones import ErrorValidacion

CLAVE = "Segura2026"


def fecha(dias):
    return (date.today() + timedelta(days=dias)).strftime("%d-%m-%Y")


class PruebasViajesAventura(unittest.TestCase):
    def setUp(self):
        self.archivo = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
        self.conexion = Conexion(self.archivo)
        self.conexion.crear_tablas()
        self.auth = Autenticacion(self.conexion)
        self.destinos = Destinos(self.conexion)
        self.paquetes = Paquetes(self.conexion, self.destinos)
        self.reservas = Reservas(self.conexion)
        self.auth.registrar("Admin", "11111111-1", "admin@va.cl", CLAVE, rol="administrador")
        self.auth.registrar("Ana", "12345678-5", "ana@correo.cl", CLAVE)
        self.auth.registrar("Luis", "9876543-3", "luis@correo.cl", CLAVE)
        self.admin = self.auth.iniciar_sesion("admin@va.cl", CLAVE)
        self.ana = self.auth.iniciar_sesion("ana@correo.cl", CLAVE)
        self.luis = self.auth.iniciar_sesion("luis@correo.cl", CLAVE)
        self.d1 = self.destinos.registrar(self.admin, "Pucón", "Lagos", "Rafting", 100000)
        self.d2 = self.destinos.registrar(self.admin, "Atacama", "Desierto", "Géiseres", 50000)
        self.p1 = self.paquetes.crear(self.admin, "Sur y Norte", [self.d1, self.d2], fecha(10), fecha(15), 5)

    def tearDown(self):
        os.remove(self.archivo)

    # ---------- Registro y validación (HU-10, HU-18)
    def test_rut_invalido(self):
        with self.assertRaises(ErrorValidacion):
            self.auth.registrar("Pedro", "12345678-9", "pedro@correo.cl", CLAVE)

    def test_correo_invalido(self):
        with self.assertRaises(ErrorValidacion):
            self.auth.registrar("Pedro", "7654321-6", "pedro-correo.cl", CLAVE)

    def test_clave_debil(self):
        with self.assertRaises(ErrorValidacion):
            self.auth.registrar("Pedro", "7654321-6", "pedro@correo.cl", "1234")

    def test_correo_repetido(self):
        with self.assertRaises(ErrorValidacion):
            self.auth.registrar("Otra Ana", "7654321-6", "ana@correo.cl", CLAVE)

    def test_clave_guardada_como_hash(self):
        with self.conexion.abrir() as bd:
            guardada = bd.execute("SELECT clave_hash FROM usuario WHERE correo = 'ana@correo.cl'").fetchone()[0]
        self.assertNotEqual(guardada, CLAVE)
        self.assertTrue(guardada.startswith("$2b$"))  # formato bcrypt

    # ---------- Inicio de sesión y bloqueo (HU-15, RNF-05)
    def test_clave_incorrecta(self):
        with self.assertRaisesRegex(ErrorAcceso, "incorrectos"):
            self.auth.iniciar_sesion("ana@correo.cl", "OtraClave1")

    def test_correo_inexistente_da_el_mismo_mensaje(self):
        with self.assertRaisesRegex(ErrorAcceso, "Correo o contraseña incorrectos"):
            self.auth.iniciar_sesion("nadie@correo.cl", CLAVE)

    def test_bloqueo_tras_3_intentos(self):
        for _ in range(2):
            with self.assertRaises(ErrorAcceso):
                self.auth.iniciar_sesion("ana@correo.cl", "Mala12345")
        with self.assertRaisesRegex(ErrorAcceso, "bloqueada"):
            self.auth.iniciar_sesion("ana@correo.cl", "Mala12345")
        # Bloqueada: ni con la clave correcta entra
        with self.assertRaisesRegex(ErrorAcceso, "bloqueada"):
            self.auth.iniciar_sesion("ana@correo.cl", CLAVE)

    def test_inyeccion_sql_en_login(self):
        with self.assertRaises(ErrorAcceso):
            self.auth.iniciar_sesion("' OR '1'='1", "' OR '1'='1")

    def test_inyeccion_sql_se_guarda_como_texto(self):
        texto = "x'); DROP TABLE usuario; --"
        self.destinos.registrar(self.admin, texto, "desc", "act", 1000)
        nombres = [d.nombre for d in self.destinos.listar()]
        self.assertIn(texto, nombres)
        with self.conexion.abrir() as bd:  # la tabla sigue existiendo
            self.assertEqual(bd.execute("SELECT COUNT(*) FROM usuario").fetchone()[0], 3)

    # ---------- Perfiles (HU-16)
    def test_cliente_no_puede_crear_destinos(self):
        with self.assertRaises(ErrorNegocio):
            self.destinos.registrar(self.ana, "Hack", "desc", "act", 1000)

    def test_admin_no_reserva(self):
        with self.assertRaises(ErrorNegocio):
            self.reservas.reservar(self.admin, self.p1, 1)

    # ---------- Destinos y paquetes (HU-01 a HU-09)
    def test_costo_cero_rechazado(self):
        with self.assertRaises(ErrorValidacion):
            self.destinos.registrar(self.admin, "Gratis", "desc", "act", 0)

    def test_costo_del_paquete_es_la_suma(self):
        paquete = self.paquetes.listar()[0]
        self.assertEqual(paquete.costo, 150000)

    def test_fecha_termino_antes_de_inicio(self):
        with self.assertRaises(ErrorValidacion):
            self.paquetes.crear(self.admin, "Mal", [self.d1], fecha(10), fecha(5), 3)

    def test_fecha_imposible(self):
        with self.assertRaises(ErrorValidacion):
            self.paquetes.crear(self.admin, "Mal", [self.d1], "31-02-2027", fecha(40), 3)

    # ---------- Reservas (HU-11 a HU-14)
    def test_reservar_descuenta_cupos_y_calcula_monto(self):
        _, monto = self.reservas.reservar(self.ana, self.p1, 2)
        self.assertEqual(monto, 300000)
        self.assertEqual(self.paquetes.listar()[0].cupos_disponibles, 3)

    def test_sin_cupos_suficientes(self):
        with self.assertRaises(ErrorNegocio):
            self.reservas.reservar(self.ana, self.p1, 6)
        self.assertEqual(self.paquetes.listar()[0].cupos_disponibles, 5)  # no cambió

    def test_cliente_solo_ve_sus_reservas(self):
        self.reservas.reservar(self.ana, self.p1, 1)
        self.reservas.reservar(self.luis, self.p1, 1)
        self.assertEqual(len(self.reservas.historial(self.ana)), 1)
        self.assertEqual(len(self.reservas.historial(self.admin)), 2)

    def test_cancelar_libera_cupos(self):
        id_reserva, _ = self.reservas.reservar(self.ana, self.p1, 2)
        self.reservas.cancelar(self.ana, id_reserva)
        self.assertEqual(self.paquetes.listar()[0].cupos_disponibles, 5)

    def test_no_cancelar_reserva_ajena(self):
        id_reserva, _ = self.reservas.reservar(self.ana, self.p1, 1)
        with self.assertRaises(ErrorNegocio):
            self.reservas.cancelar(self.luis, id_reserva)

    def test_no_eliminar_con_reservas_vigentes(self):
        self.reservas.reservar(self.ana, self.p1, 1)
        with self.assertRaises(ErrorNegocio):
            self.destinos.eliminar(self.admin, self.d1)
        with self.assertRaises(ErrorNegocio):
            self.paquetes.eliminar(self.admin, self.p1)


if __name__ == "__main__":
    unittest.main()

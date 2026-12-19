"""Acceso seguro al sistema (HU-10, HU-15a, HU-15b, HU-16, HU-17).

- Contraseñas guardadas como hash bcrypt con sal (RNF-01). bcrypt es una
  librería oficial de PyPI, hecha para contraseñas: es lenta a propósito, lo
  que dificulta adivinar claves por fuerza bruta.
- Bloqueo temporal tras 3 intentos fallidos (RNF-05).
- El mismo mensaje si el correo no existe o si la contraseña es incorrecta,
  para no revelar qué correos están registrados.
"""
import bcrypt

import validaciones as v
from errores import ErrorAcceso, ErrorValidacion
from modelos import Administrador, Cliente

MENSAJE_CREDENCIALES = "Correo o contraseña incorrectos."
RONDAS_BCRYPT = 12


class Autenticacion:
    """Registra clientes, inicia y cierra sesión, y controla los permisos."""

    def __init__(self, base_datos):
        self._base = base_datos
        self._usuario_actual = None
        self._max_intentos = base_datos.configuracion["max_intentos"]
        self._minutos_bloqueo = base_datos.configuracion["minutos_bloqueo"]
        self._hash_falso = None

    @property
    def max_intentos(self):
        return self._max_intentos

    # ------------------------------------------------------------ registro (HU-10)
    def registrar(self, nombre, rut, correo, clave):
        """Crea una cuenta de cliente. Nadie puede registrarse como administrador."""
        cliente = Cliente(None, nombre, rut, correo)
        cliente.validar_datos()
        clave = v.clave(clave)
        if self._base.existe_correo_o_rut(cliente.correo, cliente.rut):
            raise ErrorValidacion("Ya existe una cuenta con ese correo o RUT.")
        cliente = Cliente(None, cliente.nombre, cliente.rut, cliente.correo,
                          self._generar_hash(clave))
        self._base.guardar_usuario(cliente)
        return cliente

    def asegurar_administrador(self):
        """Crea la cuenta del administrador con los datos del .env si no existe (HU-15b).

        Devuelve un aviso (texto) si no se pudo crear, o None si todo está bien.
        """
        if self._base.existe_administrador():
            return None
        config = self._base.configuracion
        if not config["admin_correo"] or not config["admin_clave"]:
            return ("Todavía no existe la cuenta del administrador. Agrega ADMIN_CORREO "
                    "y ADMIN_CLAVE al archivo .env y vuelve a abrir el programa.")
        try:
            admin = Administrador(None, config["admin_nombre"], config["admin_rut"],
                                  config["admin_correo"])
            admin.validar_datos()
            clave = v.clave(config["admin_clave"])
        except ErrorValidacion as error:
            return f"Los datos del administrador en el .env no son válidos: {error}"
        admin = Administrador(None, admin.nombre, admin.rut, admin.correo,
                              self._generar_hash(clave))
        self._base.crear_administrador_inicial(admin)
        return None

    # ------------------------------------------------------------ sesión (HU-15, HU-17)
    def iniciar_sesion(self, correo, clave):
        """Devuelve el Administrador o Cliente que inició sesión.

        Lanza ErrorAcceso si faltan datos, si son incorrectos o si la cuenta
        está bloqueada.
        """
        correo = (correo or "").strip().lower()
        if not correo or not clave:
            raise ErrorAcceso("Debes ingresar tu correo y tu contraseña.")

        usuario = self._base.buscar_usuario_por_correo(correo)
        if usuario is None:
            # Se verifica igual contra un hash falso para que la respuesta tarde
            # lo mismo y no se pueda saber si el correo existe.
            self._verificar_clave(clave, self._obtener_hash_falso())
            raise ErrorAcceso(MENSAJE_CREDENCIALES)

        if usuario.esta_bloqueado():
            raise ErrorAcceso("Cuenta bloqueada temporalmente por intentos fallidos. "
                              "Intenta de nuevo en unos minutos.")

        if not self._verificar_clave(clave, usuario.clave_hash):
            if usuario.registrar_intento_fallido(self._max_intentos, self._minutos_bloqueo):
                self._bloquear_usuario(usuario)
                raise ErrorAcceso(
                    f"Cuenta bloqueada por {self._minutos_bloqueo} minutos tras "
                    f"{self._max_intentos} intentos fallidos.")
            self._base.guardar_usuario(usuario)
            raise ErrorAcceso(MENSAJE_CREDENCIALES)

        usuario.limpiar_intentos()
        self._base.guardar_usuario(usuario)
        self._usuario_actual = usuario
        return usuario

    def cerrar_sesion(self):
        """HU-17: después de cerrar sesión no se puede hacer nada sin volver a entrar."""
        self._usuario_actual = None

    def obtener_usuario_actual(self):
        return self._usuario_actual

    def tiene_permiso(self, accion):
        """HU-16: pregunta al usuario (Administrador o Cliente) si puede hacer la acción."""
        return self._usuario_actual is not None and self._usuario_actual.tiene_permiso(accion)

    # ------------------------------------------------------------ métodos privados
    @staticmethod
    def _generar_hash(clave):
        """bcrypt agrega una sal aleatoria y guarda sal y hash en un solo texto."""
        return bcrypt.hashpw(clave.encode("utf-8"),
                             bcrypt.gensalt(rounds=RONDAS_BCRYPT)).decode("utf-8")

    @staticmethod
    def _verificar_clave(clave, clave_hash):
        clave_bytes = clave.encode("utf-8")
        if len(clave_bytes) > 72:          # bcrypt no acepta claves más largas
            return False
        try:
            return bcrypt.checkpw(clave_bytes, clave_hash.encode("utf-8"))
        except ValueError:                 # hash dañado o editado a mano
            return False

    def _bloquear_usuario(self, usuario):
        """Guarda la hora hasta la que la cuenta queda bloqueada (RNF-05)."""
        self._base.guardar_usuario(usuario)

    def _obtener_hash_falso(self):
        if self._hash_falso is None:
            self._hash_falso = self._generar_hash("clave-que-no-existe-1")
        return self._hash_falso

# Viajes Aventura

Sistema de consola en Python para la agencia Viajes Aventura (ES4, TI3021 Programación Orientada a Objeto Seguro, INACAP).
Equipo: Camila Urrutia, Matías Pozo y José Castro.

## Cómo ejecutarlo

Necesitas Python 3.10 o superior.

```
pip install -r requirements.txt
copy .env.example .env        (en Mac o Linux: cp .env.example .env)
python datos_prueba.py        (solo la primera vez)
python main.py
```

Edita el archivo `.env` y cambia las contraseñas antes de cargar los datos de prueba.
Ejecútalo desde una terminal (cmd o PowerShell): en algunos editores la contraseña puede verse al escribirla.

Para correr las pruebas automáticas:

```
python -m unittest pruebas -v
```

## Archivos

| Archivo | Qué hace |
|---|---|
| `main.py` | Menús de consola. Cada perfil ve solo sus opciones. |
| `seguridad.py` | Registro, inicio de sesión, contraseñas con bcrypt y bloqueo tras 3 intentos. |
| `operaciones.py` | Destinos, paquetes y reservas: reglas del negocio y consultas SQL. |
| `validaciones.py` | Revisa RUT, correo, contraseña, números y fechas antes de guardar. |
| `modelos.py` | Clases Usuario, Administrador, Cliente, Destino, PaqueteTuristico y Reserva. |
| `conexion.py` | Abre la base de datos con la ruta del `.env` y crea las tablas. |
| `esquema.sql` | Tablas con claves primarias, foráneas y restricciones CHECK. |
| `datos_prueba.py` | Carga 1 administrador, 2 clientes, 3 destinos y 2 paquetes. |
| `pruebas.py` | 22 pruebas automáticas, incluidas las de seguridad. |

## Seguridad

- Contraseñas guardadas como hash bcrypt con sal (RNF-01). Nunca en texto plano.
- Datos sensibles en `.env`, que no se sube al repositorio (RNF-02). Se entrega `.env.example`.
- Todas las consultas usan parámetros `?`, nunca texto concatenado, para evitar inyección SQL (RNF-03).
- Bloqueo de 5 minutos tras 3 intentos fallidos (RNF-05). Se cambia en el `.env`.
- Si el correo no existe, el mensaje es el mismo que con contraseña incorrecta, para no revelar qué correos están registrados.
- Los errores de base de datos no muestran detalles técnicos al usuario.
- Cada operación revisa el perfil del usuario, no solo el menú (RNF-04).

## Decisiones

- **SQLite:** viene incluida en Python, no necesita instalar un servidor y la base queda en un archivo.
- **Eliminar es un borrado lógico:** el destino o paquete se marca como inactivo. Así no se pierden las reservas antiguas que lo usan.
- **Cuenta de administrador:** solo se crea con `datos_prueba.py`. Nadie puede registrarse como administrador desde el menú.
- **Estados de reserva:** `vigente` y `cancelada`.

## Historias de usuario cubiertas

| HU | Dónde |
|---|---|
| HU-01, 02, 03, 04 Destinos | `operaciones.py` → `Destinos` |
| HU-05, 06, 07, 09 Paquetes | `operaciones.py` → `Paquetes` |
| HU-08 Consultar paquetes disponibles | `Paquetes.listar(solo_disponibles=True)` |
| HU-10 Registrarse | `seguridad.py` → `Autenticacion.registrar` |
| HU-11, 12 Reservar y guardar reserva | `Reservas.reservar` |
| HU-13a, 13b Historial de reservas | `Reservas.historial` |
| HU-14 Cancelar reserva | `Reservas.cancelar` |
| HU-15a, 15b Iniciar sesión | `Autenticacion.iniciar_sesion` |
| HU-16 Acceso por perfil | `main.py` → `menu_usuario` y `exigir_admin` / `exigir_cliente` |
| HU-17 Cerrar sesión | opción 0 de cada menú |
| HU-18 Validar datos | `validaciones.py` |

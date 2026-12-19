# Viajes Aventura

Sistema de consola en Python para la agencia **Viajes Aventura**: gestión de destinos, paquetes
turísticos y reservas, con inicio de sesión seguro y base de datos.
ES4 de TI3021 Programación Orientada a Objeto Seguro (INACAP, 2026).

**Equipo:** Camila Urrutia (Scrum Master y base de datos) · José Castro (Product Owner y pruebas) ·
Matías Pozo (desarrollo).

- Diagramas (casos de uso, BPMN, clases, modelo de datos y relacional): [`docs/diagramas`](docs/diagramas)

## 1. Requisitos

- Python 3.10 o superior.
- Las librerías de `requirements.txt` (bcrypt y python-dotenv, desde PyPI).
- No necesita internet ni servidor: la base de datos es un archivo SQLite que se crea solo.

## 2. Instalación y primer uso

En una terminal (cmd o PowerShell), dentro de la carpeta del proyecto:

```
pip install -r requirements.txt
copy .env.example .env
```

(En Mac o Linux: `cp .env.example .env`.)

Abre el archivo `.env` con el Bloc de notas y cambia `ADMIN_CLAVE` y `CLAVE_CLIENTES_DEMO` por
contraseñas propias (8 a 64 caracteres, con letras y números). Luego:

```
python datos_prueba.py
python main.py
```

`datos_prueba.py` es opcional: carga 4 destinos, 2 paquetes y 2 clientes de ejemplo
(ana@correo.cl y luis@correo.cl). La cuenta del administrador se crea sola la primera vez que se
abre el programa, con el correo y la contraseña del `.env`. Nadie puede registrarse como
administrador desde el menú.

## 3. Cómo se usa

**Menú de inicio:** 1 Iniciar sesión · 2 Registrarme como cliente · 0 Salir.

**Administrador:** 1 Gestionar destinos (registrar, ver, modificar, eliminar) · 2 Gestionar
paquetes (crear, ver, modificar, eliminar) · 3 Ver reservas de todos los clientes · 0 Cerrar sesión.

**Cliente:** 1 Consultar paquetes disponibles · 2 Reservar · 3 Ver mi historial · 4 Cancelar una
reserva · 0 Cerrar sesión.

- Las fechas se escriben como DD-MM-AAAA y los montos en pesos, sin decimales (50000 o 50.000).
- Un paquete necesita al menos 2 destinos distintos; su costo es la suma de los destinos y se
  recalcula solo si cambia el precio de un destino.
- Al modificar, deja un campo en blanco para mantener su valor actual.
- Ctrl+C cancela la operación en curso sin guardar nada.

## 4. La base de datos (SQLite)

- El archivo `viajes_aventura.db` se crea junto al programa la primera vez (o donde indique
  `RUTA_BD` en el `.env`) usando `esquema.sql`.
- **Ingresar personas:** los clientes se registran con la opción 2 del menú de inicio; así su
  contraseña queda guardada como hash bcrypt. No se deben insertar usuarios a mano en la tabla,
  porque la columna `clave_hash` necesita un hash bcrypt válido.
- **Ver los datos:** se puede abrir `viajes_aventura.db` con
  [DB Browser for SQLite](https://sqlitebrowser.org) (gratis) en modo lectura. Si se editan datos
  ahí, hay que guardar los cambios ("Write Changes") y cerrar el programa antes de usar el sistema;
  si no, el sistema avisa que la base está ocupada.
- **Empezar de cero:** cierra el programa, borra `viajes_aventura.db` y vuelve a ejecutar
  `python main.py` (y `python datos_prueba.py` si quieres los datos de ejemplo).
- Si tienes una base creada con la versión anterior del programa (tablas `usuario`, `destino`...),
  el programa lo detecta y pide renombrarla o borrarla.

**¿Por qué SQLite y no Oracle?** SQLite viene incluida en Python, no necesita instalar un servidor
ni tener conexión, y basta con el archivo para entregar y revisar el proyecto. Oracle es más
adecuado cuando muchos usuarios trabajan a la vez desde distintos equipos, pero requiere un
servidor encendido, un usuario y contraseña de base de datos (que irían en el `.env`) y otra
librería (`oracledb`). Como todo el acceso a datos está en la clase `BaseDatos`, cambiar de motor
afectaría solo a esa clase.

## 5. Manejo de errores

El programa nunca se cierra con un error técnico. Algunos ejemplos de lo que ve el usuario:

| Situación | Mensaje |
|---|---|
| No se puede abrir la base (carpeta inexistente, sin permiso, disco desconectado) | En este momento no podemos acceder al sistema... |
| Otro programa tiene la base bloqueada | La base de datos está ocupada por otro programa... |
| Archivo dañado o que no es una base de datos | El archivo de la base de datos está dañado... |
| Falta bcrypt o python-dotenv | Falta instalar: ... Ejecuta pip install -r requirements.txt |
| Falta el `.env` o tiene valores inválidos | Aviso y se usan valores seguros por defecto |
| Dato mal ingresado (RUT, correo, fecha, número) | Explica qué corregir; no se guarda nada |
| Error no previsto | Mensaje general; el detalle técnico queda en `errores.log` |

## 6. Seguridad

- Contraseñas guardadas como hash bcrypt con sal (costo 12), nunca en texto plano (RNF-01).
- Configuración y credenciales en `.env`, que no se sube a GitHub (RNF-02). Se entrega `.env.example`.
- Todas las consultas usan parámetros `?`, nunca texto concatenado (RNF-03).
- Cada operación revisa el permiso del usuario conectado, no solo el menú (RNF-04, HU-16).
- Bloqueo temporal tras 3 intentos fallidos, con el mismo mensaje si falla el correo o la
  contraseña (RNF-05).
- Los mensajes de error no muestran detalles técnicos; quedan en `errores.log` (fuera de GitHub).

## 7. Archivos

| Archivo | Qué contiene |
|---|---|
| `main.py` | Punto de entrada: revisa Python, librerías, `.env` y base de datos, y abre el menú. |
| `menu.py` | Clase `Menu`: menús por perfil y manejo de errores en pantalla. |
| `gestion_viajes.py` | Clase `GestionViajes`: reglas de destinos, paquetes y reservas. |
| `autenticacion.py` | Clase `Autenticacion`: registro, sesión, bcrypt, bloqueo y permisos. |
| `base_datos.py` | Clase `BaseDatos`: única clase que usa SQL; traduce errores a mensajes claros. |
| `modelos.py` | Clases `Usuario` (abstracta), `Administrador`, `Cliente`, `Destino`, `PaqueteTuristico`, `Reserva`. |
| `validaciones.py` | Validación de RUT, correo, contraseña, números y fechas. |
| `errores.py` | Excepciones propias y registro de errores en `errores.log`. |
| `esquema.sql` | Tablas con PK, FK, UNIQUE, CHECK e índices. |
| `datos_prueba.py` | Datos de ejemplo para la demostración. |
| `pruebas.py` | 57 pruebas automáticas. |

## 8. Pruebas

```
python -m unittest pruebas -v
```

Usan una base temporal, así que no tocan la base real. Cubren cada historia de usuario y los
errores (base ocupada, dañada o inaccesible, datos inválidos, Ctrl+C, librería faltante).

# Diagramas de Viajes Aventura

Todos los diagramas del proyecto, en blanco y negro y en el orden en que se presentan en el informe.
Cada carpeta tiene la imagen (`.png`) y el archivo editable de [draw.io](https://app.diagrams.net) (`.drawio`).

| N° | Diagrama | Carpeta | Qué muestra |
|---|---|---|---|
| 1 | Casos de uso | [`01-casos-de-uso`](01-casos-de-uso) | Actores (Administrador y Cliente) y casos de uso CU-01 a CU-24, en 4 vistas: destinos, paquetes, reservas y acceso. |
| 2 | Procesos BPMN | [`02-bpmn`](02-bpmn) | 5 procesos con carriles Cliente/Administrador y Sistema: realizar reserva, cancelar reserva, crear, modificar y eliminar paquete. |
| 3 | Clases UML | [`03-clases-uml`](03-clases-uml) | Clases del código con atributos, métodos, herencia (Usuario → Administrador / Cliente), asociaciones y dependencias. |
| 4 | Modelo de datos | [`04-modelo-de-datos`](04-modelo-de-datos) | Entidades y relaciones de la base de datos (modelo lógico). |
| 5 | Modelo relacional | [`05-modelo-relacional`](05-modelo-relacional) | Tablas de `esquema.sql` con tipos SQLite, PK, FK, UNIQUE, CHECK e índices (modelo físico). |

## 1. Casos de uso

| Imagen | Contenido |
|---|---|
| `CU-1-destinos.png` | CU-01 a CU-04 (gestión de destinos). |
| `CU-2-paquetes.png` | CU-05 a CU-09b (gestión de paquetes). |
| `CU-3-reservas.png` | CU-08, CU-11 a CU-14 (reservas). |
| `CU-4-acceso.png` | CU-10, CU-15 a CU-19 (registro, sesión y perfiles). |

## 2. Procesos BPMN

`BPMN-1-realizar-reserva.png`, `BPMN-2-cancelar-reserva.png`, `BPMN-3-crear-paquete.png`,
`BPMN-4-modificar-paquete.png` y `BPMN-5-eliminar-paquete.png`. El archivo `procesos-bpmn.drawio`
tiene una página por proceso.

## 3. Clases UML

- `clases-uml.png` / `.drawio`: versión final, igual al código. Los nombres de métodos están en
  snake_case (PEP 8) para que coincidan exactamente con Python.
- `version-inicial/`: primer diagrama del equipo. Se conserva para mostrar qué cambió y por qué
  (ver la sección de modelado del informe): se agregó la herencia Administrador / Cliente, el costo
  pasó a ser entero en pesos y se agregaron los métodos que el código necesitó.

## 4 y 5. Modelo de datos y modelo relacional

El modelo de datos describe las entidades con tipos genéricos (texto, entero, fecha). El modelo
relacional baja ese diseño a SQLite: tipos reales, restricciones y los índices que crea `esquema.sql`.

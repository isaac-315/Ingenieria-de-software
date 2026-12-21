# SIGEM – Sistema de Gestión de Minimercado

Backend de la Tarea 02.03 de Ingeniería de Software (Universidad Politécnica Salesiana). Implementa los requerimientos de la SRS (Tarea 02.01) según el diseño de la SDD (Tarea 02.02).

**Tecnologías:** Python, FastAPI, SQLAlchemy, Alembic y PostgreSQL.

## Arquitectura

Monolito modular en capas (decisión AD-01 de la SDD). Cada módulo repite la misma estructura:

| Capa | Carpeta | Equivalente en la tarea | Responsabilidad |
|---|---|---|---|
| Presentación | `app/presentation` | Controlador | Rutas REST, validación de entradas y acceso por perfil |
| Aplicación | `app/application` | Servicio | Casos de uso |
| Dominio | `app/domain` | Modelo (reglas) | Reglas de negocio sin base de datos ni HTTP |
| Persistencia | `app/persistence` | Modelo (tablas) y repositorio | Tablas y consultas |
| Integración | `app/integration` | – | Correo, PDF, etiquetas y CSV |

Una venta registra sus detalles, el descuento de stock, el kardex y el movimiento de caja en una sola transacción (AD-02): si algo falla, no se guarda nada.

## Módulos y tareas por integrante

| Módulo | Servicios | Responsable |
|---|---|---|
| Base del proyecto | Estructura por capas, conexión a PostgreSQL, Alembic, modelos de usuario y perfil | Isaac Mora (`isaac-315`) |
| M2 Proveedores | Proveedores y pedidos | Jean Pierre Valarezo (`jean-pierre-valarezo`) |
| M3 Inventario | Productos, stock, kardex, recepciones, caducidades y etiquetas | Jean Pierre Valarezo (`jean-pierre-valarezo`) |
| M4 Ventas | Registro, consulta y anulación de ventas | Leo Vasconez (`LeoFV87`) |
| M6 Clientes | Registro y gestión de clientes | Leo Vasconez (`LeoFV87`) |
| M5 Caja | Apertura, movimientos, arqueo, cierre y autorización | Jordy Espinoza (`JordyAndresssE`) |
| M7 Reportes | Ventas, productos más vendidos, inventario valorizado, cierres y CSV | Jordy Espinoza (`JordyAndresssE`) |
| M1 Configuración | Usuarios, perfiles y claves | Jordy Espinoza (`JordyAndresssE`) |

## Instalación

Requiere Python 3.12 o superior y una base de datos PostgreSQL vacía.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Complete `DATABASE_URL` en `.env` y luego ejecute:

```powershell
alembic upgrade head
python -m app.crear_admin
uvicorn app.main:app --reload
```

`crear_admin` registra el primer administrador. Los demás usuarios se crean desde la API.

## Documentación Swagger

Con el servidor en marcha:

- Swagger UI: <http://localhost:8000/docs>
- OpenAPI: <http://localhost:8000/openapi.json>

Use el botón **Authorize** con el correo y la clave del usuario.

| Perfil | Acceso con autenticación |
|---|---|
| Administrador | Todos los módulos |
| Encargado de bodega | Inventario |
| Cajero | Ventas y caja |

## Flujo de caja

1. `POST /api/caja/sesiones`: el cajero abre la caja con un fondo inicial. Sin caja abierta no se puede vender.
2. `PATCH /api/caja/sesiones/{id}/arqueo`: bloquea nuevas ventas. No muestra el efectivo esperado.
3. `POST /api/caja/sesiones/{id}/cierre`: recibe el conteo por denominación y calcula la diferencia.
4. `PATCH /api/caja/sesiones/{id}/autorizacion`: el administrador autoriza el cierre si la diferencia supera `CAJA_UMBRAL_DIFERENCIA`.

## Pruebas

```powershell
python -m unittest discover -s tests -t .
```

Usan SQLite en memoria, por lo que no necesitan PostgreSQL.

## Pendiente respecto a la SDD

- Comprobantes electrónicos, notas de crédito y envío al SRI (RF-11).
- Promociones (RF-10), ventas en espera y pagos combinados.
- Categorías de productos, parámetros del sistema y bitácora de auditoría.
- Consentimiento y cifrado de los datos personales del cliente (RF-15).
- Autenticación en las rutas de clientes, proveedores y pedidos, que hoy son públicas.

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
| Integración | `app/integration` | – | Correo, PDF, etiquetas, CSV, XML y SRI simulado |

Una venta registra sus detalles, los pagos, el descuento de stock, el kardex, el movimiento de caja y la factura pendiente en una sola transacción (AD-02): si algo falla, no se guarda nada. La factura se envía después desde una cola guardada en la base (AD-03), así que la venta no espera al SRI.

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
| M1 Configuración | Usuarios, perfiles, claves, parámetros y bitácora | Jordy Espinoza (`JordyAndresssE`) |
| Ampliación de M3 | Categorías, edición y estado de productos, IVA por producto | Jordy Espinoza (`JordyAndresssE`) |
| Ampliación de M4 | Promociones, pagos combinados, ventas en espera, factura, nota de crédito y ticket | Jordy Espinoza (`JordyAndresssE`) |
| Ampliación de M6 | Consentimiento, cifrado, historial de compras y anonimización | Jordy Espinoza (`JordyAndresssE`) |

## Instalación

Requiere Python 3.12 o superior y una base de datos PostgreSQL vacía.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Genere la clave que cifra los datos personales de los clientes:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Complete `DATABASE_URL` y `CLAVE_DATOS_PERSONALES` en `.env`. Guarde una copia de la clave: si se pierde o se cambia, esos datos no se pueden recuperar. Luego ejecute:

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

Todas las rutas bajo `/api` exigen autenticación.

| Perfil | Acceso |
|---|---|
| Administrador | Todos los módulos |
| Encargado de bodega | Inventario, catálogo, proveedores y pedidos |
| Cajero | Ventas, caja y clientes. Consulta de promociones |

## Flujo de caja

1. `POST /api/caja/sesiones`: el cajero abre la caja con un fondo inicial. Sin caja abierta no se puede vender.
2. `PATCH /api/caja/sesiones/{id}/arqueo`: bloquea nuevas ventas. No muestra el efectivo esperado.
3. `POST /api/caja/sesiones/{id}/cierre`: recibe el conteo por denominación y calcula la diferencia.
4. `PATCH /api/caja/sesiones/{id}/autorizacion`: el administrador autoriza el cierre si la diferencia supera el parámetro `caja_umbral_diferencia`.

El arqueo se rechaza mientras haya ventas en espera.

## Ventas

- `POST /api/ventas` acepta un solo `metodo_pago` o una lista de `pagos` cuya suma sea igual al total. De la tarjeta solo se guardan los últimos cuatro dígitos.
- `POST /api/ventas/espera` guarda hasta cinco ventas por sesión de caja sin descontar stock. Se reanudan con `/cobro` o se descartan con `/cancelar`.
- Las promociones se aplican solas. No se acumulan: se usa la de mayor descuento.
- Solo el administrador anula una venta. La anulación emite una nota de crédito, y la factura original se conserva.

## Facturación electrónica

Cada venta cobrada genera la factura en XML con su clave de acceso de 49 dígitos. Este proceso envía los comprobantes pendientes y reintenta cada cinco minutos los que fallan:

```powershell
python -m app.procesar_comprobantes
```

**El SRI está simulado** (`app/integration/ventas/sri_simulado.py`): los comprobantes no se firman ni se envían al SRI real, y sus autorizaciones no tienen validez legal. Antes de facturar, configure los parámetros `negocio_*` y `sri_*` en `/api/configuracion/parametros`.

## Pruebas

```powershell
python -m unittest discover -s tests -t .
```

Usan SQLite en memoria, por lo que no necesitan PostgreSQL.

## Pendiente respecto a la SDD

- Firma electrónica y envío real al SRI: requieren el certificado del contribuyente (punto abierto en la SDD 4.4).
- Validación del XML con los esquemas oficiales del SRI.
- Impresión directa en la impresora térmica: el ticket se descarga en PDF.

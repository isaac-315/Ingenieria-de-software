import os
import unittest
from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch.dict(os.environ, {"DATABASE_URL": "sqlite://"}):
    from app.main import app
    from app.persistence.configuracion.models import PerfilModel, UsuarioModel
    from app.persistence.database import Base, get_db
    from app.presentation.inventario.acceso import hash_clave


class VentasClientesTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            for rol, correo in (
                ("Administrador", "admin@example.com"),
                ("Encargado de bodega", "bodega@example.com"),
                ("Cajero", "cajero@example.com"),
            ):
                session.add(
                    UsuarioModel(
                        nombre=rol,
                        correo=correo,
                        password_hash=hash_clave("clave-ficticia"),
                        perfil=PerfilModel(nombre=rol, descripcion=rol),
                    )
                )
            session.commit()

        def sesion_pruebas():
            with Session(engine) as session:
                yield session

        app.dependency_overrides[get_db] = sesion_pruebas
        self.addCleanup(engine.dispose)
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.api = self.enterContext(TestClient(app))
        self.api.auth = ("cajero@example.com", "clave-ficticia")

        self.url_clientes = "/api/clientes"
        self.url_ventas = "/api/ventas"
        self.url_inventario = "/api/inventario"
        self.admin = ("admin@example.com", "clave-ficticia")
        self.bodega = ("bodega@example.com", "clave-ficticia")
        self.cajero = ("cajero@example.com", "clave-ficticia")

        # Toda venta exige que el cajero tenga una sesión de caja abierta
        self.verificar(
            self.api.post(
                "/api/caja/sesiones", auth=self.cajero, json={"fondo_inicial": "50.00"}
            ),
            201,
        )

        self.datos_cliente = {
            "identificacion": "0102030405",
            "nombres": "Ana Pérez",
            "correo": "ana@example.com",
            "telefono": "0991234567",
            "direccion": "Av. Solano 123",
            "consentimiento": True,
        }

    def verificar(self, respuesta, estado):
        self.assertEqual(respuesta.status_code, estado, respuesta.text)
        return respuesta.json()

    def _crear_producto_con_stock(self, codigo, descripcion, precio, stock):
        producto = self.verificar(
            self.api.post(
                f"{self.url_inventario}/productos",
                auth=self.admin,
                json={
                    "codigo": codigo,
                    "descripcion": descripcion,
                    "unidad": "unidad",
                    "precio": precio,
                    "minimo": 2,
                    "perecible": False,
                },
            ),
            201,
        )
        if stock:
            self.verificar(
                self.api.post(
                    f"{self.url_inventario}/productos/{producto['id']}/ajustes",
                    auth=self.admin,
                    json={
                        "cantidad": stock,
                        "motivo": "Stock inicial de pruebas",
                        "documento": f"INI-{codigo}",
                    },
                ),
                201,
            )
        return producto

    def test_clientes_crud_y_validaciones(self):
        creado = self.verificar(
            self.api.post(self.url_clientes, json=self.datos_cliente), 201
        )
        self.assertTrue(creado["activo"])
        detalle = f"{self.url_clientes}/{creado['id']}"
        self.assertEqual(
            self.verificar(self.api.get(detalle), 200)["identificacion"],
            self.datos_cliente["identificacion"],
        )

        # Registro con RUC de 13 dígitos
        con_ruc = self.verificar(
            self.api.post(
                self.url_clientes,
                json={
                    **self.datos_cliente,
                    "identificacion": "0102030405001",
                    "nombres": "Comercial Ejemplo S.A.",
                },
            ),
            201,
        )
        self.assertEqual(con_ruc["identificacion"], "0102030405001")

        # Edición exitosa y conflicto al editar con identificación duplicada
        editado = self.verificar(
            self.api.put(detalle, json={**self.datos_cliente, "nombres": "Ana María Pérez"}),
            200,
        )
        self.assertEqual(editado["nombres"], "Ana María Pérez")
        self.verificar(
            self.api.put(detalle, json={**self.datos_cliente, "identificacion": "0102030405001"}),
            409,
        )

        # Cambio de estado y filtros
        inactivo = self.verificar(
            self.api.patch(f"{detalle}/estado", json={"activo": False}), 200
        )
        self.assertFalse(inactivo["activo"])
        activos = self.verificar(self.api.get(self.url_clientes, params={"activo": True}), 200)
        self.assertEqual(len(activos), 1)
        self.assertEqual(activos[0]["id"], con_ruc["id"])
        por_id = self.verificar(
            self.api.get(self.url_clientes, params={"identificacion": "0102030405"}), 200
        )
        self.assertEqual(len(por_id), 1)

        # Duplicado (409), no encontrado (404) e inválidos (422)
        self.verificar(self.api.post(self.url_clientes, json=self.datos_cliente), 409)
        self.verificar(self.api.get(f"{self.url_clientes}/999"), 404)
        for campo, valor in (
            ("identificacion", "12345"),
            ("identificacion", "12345678901"),
            ("identificacion", "010203040A"),
            ("correo", "correo-invalido"),
            ("nombres", "   "),
        ):
            with self.subTest(campo=campo, valor=valor):
                self.verificar(
                    self.api.post(self.url_clientes, json={**self.datos_cliente, campo: valor}),
                    422,
                )

    def test_venta_atomica_descuento_stock_y_kardex(self):
        # Autenticación y permisos
        self.verificar(self.api.get(self.url_ventas, auth=None), 401)
        self.verificar(self.api.get(self.url_ventas, auth=self.bodega), 403)

        cliente = self.verificar(
            self.api.post(self.url_clientes, json=self.datos_cliente), 201
        )
        arroz = self._crear_producto_con_stock("ARR-01", "Arroz", "3.33", "10.000")
        leche = self._crear_producto_con_stock("LEC-01", "Leche", "1.50", "8.000")

        # 1.500 * 3.33 = 4.995 -> 5.00; 2 * 1.50 = 3.00 -> subtotal 8.00, iva 15% = 1.20, total = 9.20
        venta = self.verificar(
            self.api.post(
                self.url_ventas,
                auth=self.cajero,
                json={
                    "numero_comprobante": "FAC-001-0001",
                    "cliente_id": cliente["id"],
                    "metodo_pago": "efectivo",
                    "detalles": [
                        {"producto_id": arroz["id"], "cantidad": "1.500"},
                        {"producto_id": leche["id"], "cantidad": "2.000"},
                    ],
                },
            ),
            201,
        )
        self.assertEqual(venta["estado"], "completada")
        self.assertEqual(venta["subtotal"], "8.00")
        self.assertEqual(venta["iva"], "1.20")
        self.assertEqual(venta["total"], "9.20")
        self.assertEqual(len(venta["detalles"]), 2)
        self.assertEqual(venta["detalles"][0]["precio_unitario"], "3.33")
        self.assertEqual(venta["detalles"][0]["subtotal"], "5.00")

        # Verificar stock actualizado
        stock = {
            p["id"]: p["stock"]
            for p in self.verificar(self.api.get(f"{self.url_inventario}/stock", auth=self.admin), 200)
        }
        self.assertEqual(stock[arroz["id"]], 8.5)
        self.assertEqual(stock[leche["id"]], 6)

        # Verificar kardex con movimientos de venta
        kardex = self.verificar(
            self.api.get(f"{self.url_inventario}/kardex", auth=self.admin), 200
        )
        movs_venta = [m for m in kardex if m["tipo"] == "venta"]
        self.assertEqual(len(movs_venta), 2)
        self.assertTrue(all(m["documento"] == "FAC-001-0001" for m in movs_venta))

        # Consulta y filtros de listado
        consultada = self.verificar(
            self.api.get(f"{self.url_ventas}/{venta['id']}", auth=self.cajero), 200
        )
        self.assertEqual(consultada["numero_comprobante"], "FAC-001-0001")
        hoy = datetime.now(UTC).date().isoformat()
        listado = self.verificar(
            self.api.get(
                self.url_ventas,
                auth=self.cajero,
                params={"fecha": hoy, "cliente_id": cliente["id"], "estado": "completada"},
            ),
            200,
        )
        self.assertEqual(len(listado), 1)

        # Comprobante duplicado rechazado con 409
        self.verificar(
            self.api.post(
                self.url_ventas,
                auth=self.cajero,
                json={
                    "numero_comprobante": "FAC-001-0001",
                    "detalles": [{"producto_id": leche["id"], "cantidad": "1"}],
                },
            ),
            409,
        )

        # Cliente inexistente (404), cliente inactivo (409) y producto inexistente (404)
        self.verificar(
            self.api.post(
                self.url_ventas,
                auth=self.cajero,
                json={
                    "cliente_id": 999,
                    "detalles": [{"producto_id": leche["id"], "cantidad": "1"}],
                },
            ),
            404,
        )
        self.verificar(
            self.api.patch(f"{self.url_clientes}/{cliente['id']}/estado", json={"activo": False}),
            200,
        )
        self.verificar(
            self.api.post(
                self.url_ventas,
                auth=self.cajero,
                json={
                    "cliente_id": cliente["id"],
                    "detalles": [{"producto_id": leche["id"], "cantidad": "1"}],
                },
            ),
            409,
        )
        self.verificar(
            self.api.post(
                self.url_ventas,
                auth=self.cajero,
                json={"detalles": [{"producto_id": 999, "cantidad": "1"}]},
            ),
            404,
        )

    def test_rechazo_por_stock_insuficiente_sin_datos_parciales(self):
        arroz = self._crear_producto_con_stock("ARR-02", "Arroz", "2.00", "5.000")
        aceite = self._crear_producto_con_stock("ACE-02", "Aceite", "4.00", "1.000")

        # Primera línea válida (2 <= 5), segunda línea sin stock suficiente (3 > 1)
        self.verificar(
            self.api.post(
                self.url_ventas,
                auth=self.cajero,
                json={
                    "numero_comprobante": "FAC-ROLLBACK-01",
                    "metodo_pago": "tarjeta",
                    "detalles": [
                        {"producto_id": arroz["id"], "cantidad": "2.000"},
                        {"producto_id": aceite["id"], "cantidad": "3.000"},
                    ],
                },
            ),
            409,
        )

        # Ni el primer producto perdió stock, ni se registró la venta ni movimientos de venta
        stock = {
            p["id"]: p["stock"]
            for p in self.verificar(self.api.get(f"{self.url_inventario}/stock", auth=self.admin), 200)
        }
        self.assertEqual(stock[arroz["id"]], 5)
        self.assertEqual(stock[aceite["id"]], 1)
        self.assertEqual(self.verificar(self.api.get(self.url_ventas, auth=self.cajero), 200), [])
        kardex = self.verificar(
            self.api.get(f"{self.url_inventario}/kardex", auth=self.admin), 200
        )
        self.assertEqual([m for m in kardex if m["tipo"] == "venta"], [])

    def test_anulacion_devuelve_stock_y_rechaza_doble_anulacion(self):
        azucar = self._crear_producto_con_stock("AZU-01", "Azúcar", "2.50", "10.000")

        venta = self.verificar(
            self.api.post(
                self.url_ventas,
                auth=self.cajero,
                json={
                    "metodo_pago": "efectivo",
                    "detalles": [{"producto_id": azucar["id"], "cantidad": "4.000"}],
                },
            ),
            201,
        )
        stock_tras_venta = self.verificar(
            self.api.get(f"{self.url_inventario}/stock", auth=self.admin), 200
        )[0]["stock"]
        self.assertEqual(stock_tras_venta, 6)

        anulada = self.verificar(
            self.api.patch(f"{self.url_ventas}/{venta['id']}/anular", auth=self.admin),
            200,
        )
        self.assertEqual(anulada["estado"], "anulada")

        # Stock restaurado y movimiento de devolución en kardex
        stock_tras_anulacion = self.verificar(
            self.api.get(f"{self.url_inventario}/stock", auth=self.admin), 200
        )[0]["stock"]
        self.assertEqual(stock_tras_anulacion, 10)
        kardex = self.verificar(
            self.api.get(
                f"{self.url_inventario}/kardex",
                auth=self.admin,
                params={"producto_id": azucar["id"]},
            ),
            200,
        )
        self.assertEqual(kardex[0]["tipo"], "devolucion")
        self.assertEqual(kardex[0]["documento"], venta["numero_comprobante"])
        self.assertEqual((kardex[0]["previo"], kardex[0]["resultante"]), (6, 10))

        # Intentar anular por segunda vez debe devolver 409
        self.verificar(
            self.api.patch(f"{self.url_ventas}/{venta['id']}/anular", auth=self.admin),
            409,
        )

    def test_documentacion_openapi(self):
        esquema = self.verificar(self.api.get("/openapi.json"), 200)
        rutas = esquema["paths"]
        for ruta in (
            "/api/clientes",
            "/api/clientes/{cliente_id}",
            "/api/clientes/{cliente_id}/estado",
            "/api/ventas",
            "/api/ventas/{venta_id}",
            "/api/ventas/{venta_id}/anular",
        ):
            with self.subTest(ruta=ruta):
                self.assertIn(ruta, rutas)

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch.dict(os.environ, {"DATABASE_URL": "sqlite://"}):
    from app.main import app
    from app.persistence.database import Base, get_db
    from app.persistence.configuracion.models import PerfilModel, UsuarioModel
    from app.presentation.inventario.acceso import hash_clave


class ProveedoresTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            for rol, correo in (
                ("Administrador", "admin@example.com"),
                ("Encargado de bodega", "bodega@example.com"),
            ):
                session.add(UsuarioModel(
                    nombre=rol, correo=correo, password_hash=hash_clave("clave-ficticia"),
                    perfil=PerfilModel(nombre=rol, descripcion=rol),
                ))
            session.commit()

        def sesion_pruebas():
            with Session(engine) as session:
                yield session

        app.dependency_overrides[get_db] = sesion_pruebas
        self.addCleanup(engine.dispose)
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.api = self.enterContext(TestClient(app))
        self.api.auth = ("bodega@example.com", "clave-ficticia")
        self.url = "/api/proveedores"
        self.datos = {
            "razon_social": "Distribuidora ficticia",
            "ruc": "0000000000001",
            "persona_contacto": "Contacto ficticio",
            "telefono": "0000000000",
            "correo": "pruebas@example.com",
            "direccion": "Dirección ficticia",
            "condicion_pago": 15,
            "dias_entrega": 2,
            "productos_suministrados": ["Arroz"],
        }

    def verificar(self, respuesta, estado):
        self.assertEqual(respuesta.status_code, estado, respuesta.text)
        return respuesta.json()

    def test_registro_edicion_e_inactivacion(self):
        respuesta = self.verificar(self.api.post(self.url, json=self.datos), 201)
        detalle = f"{self.url}/{respuesta['id']}"
        self.assertEqual(self.verificar(self.api.get(detalle), 200)["ruc"], self.datos["ruc"])
        edicion = self.api.put(detalle, json={**self.datos, "dias_entrega": 3})
        self.assertEqual(self.verificar(edicion, 200)["dias_entrega"], 3)
        cambio = self.api.patch(f"{detalle}/estado", json={"activo": False})
        self.assertFalse(self.verificar(cambio, 200)["activo"])
        self.assertEqual(self.verificar(self.api.get(self.url, params={"activo": True}), 200), [])
        self.assertEqual(len(self.verificar(self.api.get(self.url), 200)), 1)

    def test_validaciones_y_ruc_duplicado(self):
        for campo, valor in (("ruc", "123"), ("condicion_pago", 12), ("dias_entrega", -1)):
            with self.subTest(campo=campo):
                self.verificar(self.api.post(self.url, json={**self.datos, campo: valor}), 422)
        self.verificar(self.api.post(self.url, json=self.datos), 201)
        self.verificar(self.api.post(self.url, json=self.datos), 409)
        self.verificar(self.api.get(f"{self.url}/999"), 404)

    def test_documentacion(self):
        self.assertEqual(self.api.get("/docs").status_code, 200)
        self.assertIn(self.url, self.verificar(self.api.get("/openapi.json"), 200)["paths"])

    def test_pedido_recepcion_factura_e_historial(self):
        proveedor = self.verificar(self.api.post(self.url, json=self.datos), 201)
        pedidos = "/api/pedidos-proveedor"
        datos = {
            "proveedor_id": proveedor["id"],
            "detalles": [{"producto": "Arroz", "cantidad": "5.500", "costo_unitario": "2.25"}],
        }
        pedido = self.verificar(self.api.post(pedidos, json=datos), 201)
        self.assertEqual(pedido["estado"], "borrador")
        linea = str(pedido["detalles"][0]["id"])
        url = f"{pedidos}/{pedido['id']}"
        pdf = self.api.get(f"{url}/pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.headers["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        recepcion = f"{url}/recepciones"
        self.verificar(self.api.post(recepcion, json={"cantidades": {linea: "1.5"}}), 409)
        self.verificar(self.api.patch(f"{url}/estado", json={"estado": "enviada"}), 200)
        parcial = self.verificar(
            self.api.post(recepcion, json={"cantidades": {linea: "1.5"}}), 200
        )
        self.assertEqual(parcial["estado"], "recibida_parcialmente")
        self.verificar(self.api.post(recepcion, json={"cantidades": {linea: "5"}}), 409)
        factura = {"numero": "FICTICIA-001", "valor": "3.38", "vencimiento": "2027-01-10"}
        con_factura = self.verificar(self.api.post(f"{url}/facturas", json=factura), 201)
        self.verificar(self.api.post(f"{url}/facturas", json=factura), 409)
        filtro = {"proveedor_id": proveedor["id"], "desde": pedido["fecha"], "estado": parcial["estado"]}
        historial = self.verificar(self.api.get(pedidos, params=filtro), 200)
        self.assertEqual(historial["total_comprado"], "3.38")
        self.assertEqual(historial["facturas_pendientes"][0]["vencimiento"], "2027-01-10")
        completa = self.verificar(
            self.api.post(recepcion, json={"cantidades": {linea: "4"}}), 200
        )
        self.assertEqual(completa["estado"], "recibida")
        self.verificar(self.api.patch(f"{url}/estado", json={"estado": "anulada"}), 409)
        factura_id = con_factura["facturas"][0]["id"]
        self.verificar(self.api.patch(f"{url}/facturas/{factura_id}/pagada"), 200)
        historial = self.verificar(self.api.get(pedidos), 200)
        self.assertEqual(historial["facturas_pendientes"], [])

    def test_anular_borrador_y_conservar_pedido_al_inactivar_proveedor(self):
        proveedor = self.verificar(self.api.post(self.url, json=self.datos), 201)
        datos = {
            "proveedor_id": proveedor["id"],
            "detalles": [{"producto": "Arroz", "cantidad": 1, "costo_unitario": 2}],
        }
        pedidos = "/api/pedidos-proveedor"
        pedido = self.verificar(self.api.post(pedidos, json=datos), 201)
        estado = f"{pedidos}/{pedido['id']}/estado"
        self.assertEqual(
            self.verificar(self.api.patch(estado, json={"estado": "anulada"}), 200)["estado"],
            "anulada",
        )
        self.verificar(
            self.api.patch(f"{self.url}/{proveedor['id']}/estado", json={"activo": False}), 200
        )
        self.verificar(self.api.post(pedidos, json=datos), 409)
        self.verificar(self.api.get(f"{pedidos}/{pedido['id']}"), 200)

    def test_inventario_recepcion_atomica_stock_kardex_y_etiqueta(self):
        inventario = "/api/inventario"
        auth = ("bodega@example.com", "clave-ficticia")
        admin = ("admin@example.com", "clave-ficticia")
        self.verificar(self.api.get(f"{inventario}/stock", auth=None), 401)
        producto = self.verificar(self.api.post(f"{inventario}/productos", auth=auth, json={
            "codigo": "ARROZ-01", "descripcion": "Arroz", "unidad": "kg",
            "precio": "3.00", "minimo": 2, "perecible": True,
        }), 201)
        proveedor = self.verificar(self.api.post(self.url, json=self.datos), 201)
        pedidos = "/api/pedidos-proveedor"
        pedido = self.verificar(self.api.post(pedidos, json={
            "proveedor_id": proveedor["id"],
            "detalles": [{"producto": "Arroz", "cantidad": 20, "costo_unitario": 2}],
        }), 201)
        pedido_url = f"{pedidos}/{pedido['id']}"
        self.verificar(self.api.patch(f"{pedido_url}/estado", json={"estado": "enviada"}), 200)
        linea = {
            "producto_id": producto["id"], "detalle_pedido_id": pedido["detalles"][0]["id"],
            "lote": "LOTE-1", "ubicacion": "Percha 1", "cantidad": 8, "costo_unitario": "2.00",
        }
        entrada = {
            "referencia": "REC-001", "proveedor_id": proveedor["id"], "pedido_id": pedido["id"],
            "factura": "FICTICIA-001", "lineas": [
                {**linea, "caducidad": "2025-01-01"}, linea,
            ],
        }
        url = f"{inventario}/recepciones"
        self.verificar(self.api.post(url, auth=auth, json=entrada), 422)
        stock = self.verificar(self.api.get(f"{inventario}/stock", auth=auth), 200)
        self.assertEqual(stock[0]["stock"], 0)
        estado = self.verificar(self.api.get(pedido_url), 200)
        self.assertEqual(estado["estado"], "enviada")
        entrada["lineas"] = [entrada["lineas"][0]]
        parcial = self.verificar(self.api.post(url, auth=auth, json=entrada), 201)
        self.assertEqual(parcial["estado_pedido"], "recibida_parcialmente")
        self.verificar(self.api.post(url, auth=auth, json=entrada), 409)
        siguiente = {**linea, "cantidad": 12, "costo_unitario": "3.00", "caducidad": "2025-01-01"}
        completa = self.verificar(self.api.post(url, auth=auth, json={
            **entrada, "referencia": "REC-002", "lineas": [siguiente],
        }), 201)
        self.assertEqual(completa["estado_pedido"], "recibida")
        stock = self.verificar(self.api.get(f"{inventario}/stock", auth=auth), 200)
        self.assertEqual(stock[0]["costo"], 2.6)
        producto_url = f"{inventario}/productos/{producto['id']}"
        ajuste = {"cantidad": -18, "motivo": "Conteo físico", "documento": "AJ-001"}
        self.verificar(self.api.post(f"{producto_url}/ajustes", auth=auth, json=ajuste), 403)
        self.verificar(self.api.post(f"{producto_url}/ajustes", auth=admin, json=ajuste), 201)
        self.verificar(self.api.post(
            f"{producto_url}/ajustes", auth=admin, json={**ajuste, "cantidad": -3}
        ), 409)
        kardex = self.verificar(self.api.get(f"{inventario}/kardex", auth=auth), 200)
        self.assertEqual([(m["previo"], m["resultante"]) for m in kardex], [(20, 2), (8, 20), (0, 8)])
        avisos = self.verificar(self.api.get(f"{inventario}/stock?bajo_minimo=true", auth=auth), 200)
        self.assertEqual(len(avisos), 1)
        lotes = self.verificar(self.api.get(f"{inventario}/caducidades", auth=auth), 200)
        self.assertEqual(len(lotes), 2)
        pdf = self.api.get(f"{inventario}/etiquetas", auth=auth, params={"productos": producto["id"]})
        self.assertEqual(pdf.status_code, 200, pdf.text)
        self.assertTrue(pdf.content.startswith(b"%PDF-"))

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


class ProveedoresTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(engine)

        def sesion_pruebas():
            with Session(engine) as session:
                yield session

        app.dependency_overrides[get_db] = sesion_pruebas
        self.addCleanup(engine.dispose)
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.api = self.enterContext(TestClient(app))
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

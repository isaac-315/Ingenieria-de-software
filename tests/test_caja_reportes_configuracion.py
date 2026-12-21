import os
import unittest
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch.dict(os.environ, {"DATABASE_URL": "sqlite://"}):
    from app.domain.caja.reglas import calcular_efectivo_esperado, requiere_autorizacion
    from app.integration.reportes.exportador_csv import generar_csv
    from app.main import app
    from app.persistence.caja.models import SesionCajaModel
    from app.persistence.configuracion.models import PerfilModel, UsuarioModel
    from app.persistence.database import Base, get_db
    from app.presentation.inventario.acceso import hash_clave


CLAVE = "clave-ficticia"


class BaseApi(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(self.engine)
        with Session(self.engine) as session:
            perfiles = {
                nombre: PerfilModel(nombre=nombre, descripcion=nombre)
                for nombre in ("Administrador", "Encargado de bodega", "Cajero")
            }
            for perfil, correo in (
                ("Administrador", "admin@example.com"),
                ("Encargado de bodega", "bodega@example.com"),
                ("Cajero", "cajero@example.com"),
                ("Cajero", "cajero2@example.com"),
            ):
                session.add(UsuarioModel(
                    nombre=correo, correo=correo, password_hash=hash_clave(CLAVE),
                    perfil=perfiles[perfil],
                ))
            session.commit()

        def sesion_pruebas():
            with Session(self.engine) as session:
                yield session

        app.dependency_overrides[get_db] = sesion_pruebas
        self.addCleanup(self.engine.dispose)
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.api = self.enterContext(TestClient(app))
        self.admin = ("admin@example.com", CLAVE)
        self.bodega = ("bodega@example.com", CLAVE)
        self.cajero = ("cajero@example.com", CLAVE)
        self.cajero2 = ("cajero2@example.com", CLAVE)
        self.caja = "/api/caja/sesiones"

    def pedir(self, metodo, url, estado, auth=None, **kwargs):
        respuesta = self.api.request(metodo, url, auth=auth or self.cajero, **kwargs)
        self.assertEqual(respuesta.status_code, estado, respuesta.text)
        return respuesta.json() if respuesta.content else None

    def abrir(self, auth=None, fondo="50.00"):
        return self.pedir("POST", self.caja, 201, auth, json={"fondo_inicial": fondo})["id"]

    def producto(self, stock="10"):
        """Producto de $2.00: con IVA del 15 % cada unidad cuesta $2.30."""
        id = self.pedir("POST", "/api/inventario/productos", 201, self.admin, json={
            "codigo": "ARR-01", "descripcion": "Arroz", "unidad": "unidad",
            "precio": "2.00", "minimo": 1, "perecible": False,
        })["id"]
        self.pedir("POST", f"/api/inventario/productos/{id}/ajustes", 201, self.admin, json={
            "cantidad": stock, "motivo": "Stock inicial", "documento": "INI-1",
        })
        return id

    def vender(self, producto, cantidad="1", metodo="efectivo", estado=201, auth=None, **extra):
        return self.pedir("POST", "/api/ventas", estado, auth, json={
            "metodo_pago": metodo, **extra,
            "detalles": [{"producto_id": producto, "cantidad": cantidad}],
        })

    def cerrar(self, sesion, conteo, estado=201, observacion=None, auth=None):
        return self.pedir("POST", f"{self.caja}/{sesion}/cierre", estado, auth, json={
            "conteo": [{"denominacion": d, "cantidad": c} for d, c in conteo],
            "observacion": observacion,
        })


class CajaTest(BaseApi):
    def test_reglas_de_dominio(self):
        esperado = calcular_efectivo_esperado(Decimal("50"), [
            ("venta", "efectivo", Decimal("10")), ("venta", "tarjeta", Decimal("99")),
            ("ingreso", "efectivo", Decimal("5")), ("egreso", "efectivo", Decimal("3")),
            ("anulacion", "efectivo", Decimal("2")),
        ])
        self.assertEqual(esperado, Decimal("60"))
        self.assertFalse(requiere_autorizacion(Decimal("-1.00"), Decimal("1.00")))
        self.assertTrue(requiere_autorizacion(Decimal("-1.01"), Decimal("1.00")))

    def test_venta_exige_caja_abierta_y_no_deja_datos_parciales(self):
        producto = self.producto()
        self.vender(producto, estado=409)
        self.assertEqual(self.pedir("GET", "/api/ventas", 200), [])

        sesion = self.abrir()
        self.vender(producto, cantidad="99", estado=409)
        self.assertEqual(self.pedir("GET", f"{self.caja}/{sesion}/movimientos", 200), [])

        self.assertEqual(self.vender(producto)["sesion_caja_id"], sesion)
        self.vender(producto, metodo="cheque", estado=422)

    def test_cierre_cuadrado(self):
        producto = self.producto()
        sesion = self.abrir()
        self.vender(producto, "2")  # 4.60 en efectivo
        self.vender(producto, "1", "tarjeta")  # no afecta al efectivo
        url = f"{self.caja}/{sesion}"
        self.pedir("POST", f"{url}/movimientos", 201,
                   json={"tipo": "ingreso", "monto": "5.40", "motivo": "Cambio"})
        self.pedir("POST", f"{url}/movimientos", 201,
                   json={"tipo": "egreso", "monto": "10.00", "motivo": "Compra de fundas"})
        self.pedir("POST", f"{url}/movimientos", 409,
                   json={"tipo": "egreso", "monto": "50.01", "motivo": "Más de lo que hay"})

        self.cerrar(sesion, [("50", 1)], 409)  # falta iniciar el arqueo
        arqueo = self.pedir("PATCH", f"{url}/arqueo", 200)
        self.assertEqual(arqueo["estado"], "en_arqueo")
        self.assertNotIn("efectivo_esperado", arqueo)
        self.vender(producto, estado=409)
        self.pedir("POST", self.caja, 409, json={"fondo_inicial": "1"})
        self.cerrar(sesion, [("3", 1)], 422)  # denominación inexistente

        cierre = self.cerrar(sesion, [("20.00", 2), ("10", 1)])
        self.assertEqual(cierre["efectivo_esperado"], "50.00")
        self.assertEqual(cierre["efectivo_contado"], "50.00")
        self.assertEqual(cierre["diferencia"], "0.00")
        self.assertEqual(cierre["sesion"]["estado"], "cerrada")
        self.cerrar(sesion, [("50", 1)], 409)
        self.pedir("GET", f"{self.caja}/actual", 404)
        self.abrir()

    def test_diferencia_mayor_al_umbral_requiere_administrador(self):
        sesion = self.abrir()
        url = f"{self.caja}/{sesion}"
        self.pedir("PATCH", f"{url}/arqueo", 200)
        self.cerrar(sesion, [("20", 2)], 422)
        cierre = self.cerrar(sesion, [("20", 2)], observacion="Falta un billete")
        self.assertEqual(cierre["diferencia"], "-10.00")
        self.assertEqual(cierre["sesion"]["estado"], "pendiente_autorizacion")

        self.pedir("PATCH", f"{url}/autorizacion", 403)
        autorizado = self.pedir("PATCH", f"{url}/autorizacion", 200, self.admin)
        self.assertEqual(autorizado["sesion"]["estado"], "cerrada")
        self.assertIsNotNone(autorizado["autorizador_id"])
        self.pedir("PATCH", f"{url}/autorizacion", 409, self.admin)

    def test_anulacion_devuelve_el_efectivo(self):
        producto = self.producto()
        sesion = self.abrir()
        venta = self.vender(producto)
        self.pedir("PATCH", f"/api/ventas/{venta['id']}/anular", 200, self.admin)
        tipos = [m["tipo"] for m in self.pedir("GET", f"{self.caja}/{sesion}/movimientos", 200)]
        self.assertEqual(tipos, ["venta", "anulacion"])

        # Con la caja original cerrada, el dinero sale de la caja de quien anula.
        venta = self.vender(producto)
        self.pedir("PATCH", f"{self.caja}/{sesion}/arqueo", 200)
        self.cerrar(sesion, [("50", 1), ("2", 1), ("0.10", 3)])
        anular = f"/api/ventas/{venta['id']}/anular"
        self.pedir("PATCH", anular, 409, self.admin)
        self.assertEqual(
            self.pedir("GET", f"/api/ventas/{venta['id']}", 200)["estado"], "completada"
        )
        caja_admin = self.abrir(self.admin)
        self.pedir("PATCH", anular, 200, self.admin)
        movimientos = self.pedir("GET", f"{self.caja}/{caja_admin}/movimientos", 200, self.admin)
        self.assertEqual([m["monto"] for m in movimientos], ["2.30"])

    def test_permisos_y_sesion_unica(self):
        self.assertEqual(self.api.get(self.caja).status_code, 401)
        self.pedir("GET", self.caja, 403, self.bodega)
        sesion = self.abrir()
        self.pedir("POST", self.caja, 409, json={"fondo_inicial": "1"})
        self.pedir("POST", self.caja, 422, self.cajero2, json={"fondo_inicial": "-1"})
        self.pedir("GET", f"{self.caja}/{sesion}/movimientos", 403, self.cajero2)
        self.pedir("PATCH", f"{self.caja}/{sesion}/arqueo", 403, self.cajero2)
        self.pedir("PATCH", f"{self.caja}/999/arqueo", 404)
        self.assertEqual(self.pedir("GET", self.caja, 200, self.cajero2), [])
        self.assertEqual(len(self.pedir("GET", self.caja, 200, self.admin)), 1)

        # La base de datos también lo impide si dos aperturas llegan a la vez.
        with Session(self.engine) as session:
            existente = session.get(SesionCajaModel, sesion)
            session.add(SesionCajaModel(
                usuario_id=existente.usuario_id, fondo_inicial=0, estado="abierta",
                apertura=datetime.now(UTC),
            ))
            with self.assertRaises(IntegrityError):
                session.flush()


class ReportesTest(BaseApi):
    def setUp(self):
        super().setUp()
        hoy = datetime.now(UTC).date().isoformat()
        self.periodo = {"desde": hoy, "hasta": hoy}

    def test_ventas_y_productos_excluyen_anuladas(self):
        producto = self.producto()
        self.abrir()
        self.vender(producto, "2", numero_comprobante="=1+1")
        self.vender(producto, "1", "tarjeta")
        anulada = self.vender(producto, "3")
        self.pedir("PATCH", f"/api/ventas/{anulada['id']}/anular", 200, self.admin)

        resumen = self.pedir("GET", "/api/reportes/ventas", 200, self.admin, params=self.periodo)
        self.assertEqual((resumen["cantidad"], resumen["anuladas"]), (2, 1))
        self.assertEqual(
            (resumen["subtotal"], resumen["iva"], resumen["total"]), ("6.00", "0.90", "6.90")
        )
        self.assertEqual(resumen["ticket_promedio"], "3.45")
        self.assertEqual(
            {m["metodo_pago"]: m["total"] for m in resumen["por_metodo_pago"]},
            {"efectivo": "4.60", "tarjeta": "2.30"},
        )
        vendidos = self.pedir("GET", "/api/reportes/productos-mas-vendidos", 200, self.admin,
                              params=self.periodo)
        self.assertEqual(len(vendidos), 1)
        self.assertEqual(Decimal(vendidos[0]["cantidad"]), 3)
        self.assertEqual(vendidos[0]["importe"], "6.00")

        csv = self.api.get("/api/reportes/ventas/csv", auth=self.admin, params=self.periodo)
        self.assertEqual(csv.status_code, 200)
        self.assertEqual(len(csv.content.decode("utf-8-sig").splitlines()), 4)
        self.assertIn("'=1+1", csv.text)

    def test_inventario_y_cierres(self):
        self.producto(stock="1")
        inventario = self.pedir("GET", "/api/reportes/inventario", 200, self.admin)
        self.assertEqual(inventario["productos_bajo_minimo"], 1)
        sesion = self.abrir()
        self.pedir("PATCH", f"{self.caja}/{sesion}/arqueo", 200)
        self.cerrar(sesion, [("50", 1), ("0.50", 1)])
        cierres = self.pedir("GET", "/api/reportes/cierres-caja", 200, self.admin,
                             params=self.periodo)
        self.assertEqual([c["diferencia"] for c in cierres], ["0.50"])

    def test_sin_datos_permisos_y_periodo_invalido(self):
        url = "/api/reportes/ventas"
        vacio = self.pedir("GET", url, 200, self.admin, params=self.periodo)
        self.assertEqual((vacio["cantidad"], vacio["ticket_promedio"]), (0, "0.00"))
        self.pedir("GET", url, 403, params=self.periodo)
        self.pedir("GET", url, 422, self.admin,
                   params={"desde": "2026-02-01", "hasta": "2026-01-01"})
        self.pedir("GET", url, 422, self.admin,
                   params={"desde": "2020-01-01", "hasta": "2026-01-01"})

    def test_csv_conserva_numeros_negativos(self):
        self.assertIn(b"-5.00", generar_csv(("valor",), [(Decimal("-5.00"),)]))
        self.assertNotIn(b"'-5.00", generar_csv(("valor",), [(Decimal("-5.00"),)]))


class ConfiguracionTest(BaseApi):
    def setUp(self):
        super().setUp()
        self.url = "/api/configuracion/usuarios"
        perfiles = self.pedir("GET", "/api/configuracion/perfiles", 200, self.admin)
        self.perfiles = {p["nombre"]: p["id"] for p in perfiles}
        self.datos = {
            "nombre": "Ana", "correo": "ana@example.com", "perfil_id": self.perfiles["Cajero"],
        }

    def test_ciclo_de_usuario(self):
        nuevo = {**self.datos, "clave": "clave-inicial"}
        creado = self.pedir("POST", self.url, 201, self.admin, json=nuevo)
        self.assertFalse({"clave", "password_hash"} & creado.keys())
        detalle = f"{self.url}/{creado['id']}"
        self.pedir("GET", self.caja, 200, ("ana@example.com", "clave-inicial"))

        self.pedir("PUT", f"{detalle}/clave", 204, self.admin, json={"clave": "clave-cambiada"})
        self.pedir("GET", self.caja, 401, ("ana@example.com", "clave-inicial"))
        ana = ("ana@example.com", "clave-cambiada")
        self.pedir("GET", self.caja, 200, ana)

        bodega = {**self.datos, "perfil_id": self.perfiles["Encargado de bodega"]}
        editado = self.pedir("PUT", detalle, 200, self.admin, json=bodega)
        self.assertEqual(editado["perfil"]["nombre"], "Encargado de bodega")
        self.pedir("GET", self.caja, 403, ana)

        self.pedir("PATCH", f"{detalle}/estado", 200, self.admin, json={"activo": False})
        self.pedir("GET", self.caja, 401, ana)
        inactivos = self.pedir("GET", self.url, 200, self.admin, params={"activo": False})
        self.assertEqual([u["id"] for u in inactivos], [creado["id"]])

    def test_validaciones_y_permisos(self):
        self.pedir("GET", self.url, 403)
        nuevo = {**self.datos, "clave": "clave-inicial"}
        self.pedir("POST", self.url, 409, self.admin, json={**nuevo, "correo": "Cajero@example.com"})
        self.pedir("POST", self.url, 404, self.admin, json={**nuevo, "perfil_id": 999})
        self.pedir("GET", f"{self.url}/999", 404, self.admin)
        respuesta = self.api.post(self.url, auth=self.admin, json={**nuevo, "clave": "corta"})
        self.assertEqual(respuesta.status_code, 422)

    def test_administrador_no_puede_quitarse_el_acceso(self):
        usuarios = self.pedir("GET", self.url, 200, self.admin)
        admin = next(u for u in usuarios if u["correo"] == "admin@example.com")
        detalle = f"{self.url}/{admin['id']}"
        self.pedir("PATCH", f"{detalle}/estado", 409, self.admin, json={"activo": False})
        self.pedir("PUT", detalle, 409, self.admin, json={
            "nombre": "Admin", "correo": "admin@example.com", "perfil_id": self.perfiles["Cajero"],
        })

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from xml.etree.ElementTree import fromstring

from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.test_caja_reportes_configuracion import BaseApi
from app.application.ventas.facturacion import FacturacionServicio
from app.domain.fechas import hoy_local
from app.domain.ventas.facturacion import SriNoDisponible, digito_modulo_11
from app.domain.ventas.promociones import calcular_descuento
from app.domain.ventas.reglas import calcular_totales
from app.integration.ventas.sri_simulado import SriSimulado
from app.persistence.configuracion.models import BitacoraModel
from app.persistence.ventas.comprobantes import ComprobanteModel, OutboxModel


CLIENTE = {
    "identificacion": "0102030405", "nombres": "Ana Pérez", "correo": "ana@example.com",
    "telefono": "0991234567", "direccion": "Av. Solano 123", "consentimiento": True,
}


class BaseSdd(BaseApi):
    def eventos(self, evento):
        return self.pedir("GET", "/api/configuracion/bitacora", 200, self.admin,
                          params={"evento": evento})

    def parametro(self, clave, valor, estado=200):
        return self.pedir("PUT", f"/api/configuracion/parametros/{clave}", estado, self.admin,
                          json={"valor": valor})

    def stock(self):
        return self.pedir("GET", "/api/inventario/stock", 200, self.admin)[0]["stock"]

    def promocion(self, estado=201, **datos):
        hoy = hoy_local().isoformat()
        return self.pedir("POST", "/api/promociones", estado, self.admin, json={
            "nombre": "Oferta", "tipo": "porcentaje", "valor": "10",
            "fecha_inicio": hoy, "fecha_fin": hoy, **datos,
        })


class CatalogoTest(BaseSdd):
    def test_categorias_y_productos(self):
        url = "/api/inventario/categorias"
        categoria = self.pedir("POST", url, 201, self.bodega, json={"nombre": "Granos"})
        self.pedir("POST", url, 409, self.bodega, json={"nombre": "Granos"})
        self.pedir("POST", url, 403, json={"nombre": "Otra"})
        producto = self.producto()
        detalle = f"/api/inventario/productos/{producto}"
        datos = {"descripcion": "Arroz blanco", "unidad": "unidad", "minimo": 1, "tarifa_iva": "0"}
        self.pedir("PUT", detalle, 404, self.bodega, json={**datos, "categoria_id": 999})
        self.pedir("PUT", detalle, 422, self.bodega, json={**datos, "tarifa_iva": "13"})
        self.pedir("PUT", detalle, 200, self.bodega,
                   json={**datos, "categoria_id": categoria["id"]})
        encontrados = self.pedir("GET", "/api/inventario/productos", 200, self.bodega,
                                 params={"categoria_id": categoria["id"], "texto": "blanco"})
        self.assertEqual([p["id"] for p in encontrados], [producto])

        self.abrir()
        venta = self.vender(producto)
        self.assertEqual((venta["iva"], venta["total"]), ("0.00", "2.00"))
        self.pedir("PATCH", f"{detalle}/estado", 200, self.bodega, json={"activo": False})
        self.vender(producto, estado=409)

    def test_cajero_busca_por_codigo(self):
        producto = self.producto()
        encontrado = self.pedir("GET", "/api/ventas/productos/ARR-01", 200)
        self.assertEqual(encontrado["id"], producto)
        self.pedir("GET", f"/api/ventas/productos/{encontrado['codigo_barras']}", 200)
        self.pedir("GET", "/api/ventas/productos/NADA", 404)


class ConfiguracionSddTest(BaseSdd):
    def test_parametros_validan_y_se_aplican(self):
        self.parametro("iva_general", "13", 422)
        self.parametro("no_existe", "1", 404)
        self.pedir("GET", "/api/configuracion/parametros", 403)
        self.parametro("iva_general", "5")
        self.assertEqual(self.eventos("parametro_actualizado")[0]["valor_nuevo"], "5")
        producto = self.producto()
        sesion = self.abrir()
        self.assertEqual(self.vender(producto)["iva"], "0.10")

        self.parametro("caja_umbral_diferencia", "20")
        self.pedir("PATCH", f"{self.caja}/{sesion}/arqueo", 200)
        cierre = self.cerrar(sesion, [("50", 1), ("10", 1)])
        self.assertEqual(cierre["sesion"]["estado"], "cerrada")

    def test_bitacora_no_se_puede_modificar(self):
        self.parametro("iva_general", "5")
        with Session(self.engine) as session:
            evento = session.query(BitacoraModel).first()
            evento.evento = "alterado"
            with self.assertRaises(RuntimeError):
                session.flush()


class VentasSddTest(BaseSdd):
    def setUp(self):
        super().setUp()
        self.id = self.producto()
        self.sesion = self.abrir()

    def test_iva_por_tarifa(self):
        lineas = [(Decimal("1.00"), Decimal("15")), (Decimal("3.00"), Decimal("0"))]
        self.assertEqual(calcular_totales(lineas),
                         (Decimal("4.00"), Decimal("0.15"), Decimal("4.15")))

    def test_pagos_combinados(self):
        pagos = [
            {"metodo": "efectivo", "valor": "2.00", "recibido": "5.00"},
            {"metodo": "tarjeta", "valor": "2.60", "ultimos_digitos": "1234"},
        ]
        venta = self.vender(self.id, "2", pagos=pagos)
        self.assertEqual(venta["metodo_pago"], "mixto")
        self.assertEqual(venta["pagos"][0]["vuelto"], "3.00")
        movimientos = self.pedir("GET", f"{self.caja}/{self.sesion}/movimientos", 200)
        self.assertEqual(sorted(m["monto"] for m in movimientos), ["2.00", "2.60"])
        hoy = datetime.now(UTC).date().isoformat()
        reporte = self.pedir("GET", "/api/reportes/ventas", 200, self.admin,
                             params={"desde": hoy, "hasta": hoy})
        self.assertEqual(reporte["cantidad"], 1)
        self.assertEqual({m["metodo_pago"]: m["total"] for m in reporte["por_metodo_pago"]},
                         {"efectivo": "2.00", "tarjeta": "2.60"})

        self.vender(self.id, "1", pagos=pagos, estado=422)  # no suman el total
        for pago in (
            {"metodo": "efectivo", "valor": "2.30", "recibido": "1.00"},
            {"metodo": "tarjeta", "valor": "2.30", "ultimos_digitos": "12345"},
            {"metodo": "tarjeta", "valor": "2.30", "referencia": "4111 1111 1111 1111"},
        ):
            with self.subTest(pago=pago):
                self.vender(self.id, pagos=[pago], estado=422)
        self.assertEqual(self.stock(), 8)

    def test_promociones(self):
        self.assertEqual(
            calcular_descuento("monto_fijo", Decimal("9"), Decimal("2"), Decimal("2")),
            Decimal("4.00"),
        )
        self.promocion(422)
        self.promocion(404, productos=[999])
        self.promocion(422, productos=[self.id], valor="101")
        ayer = (hoy_local() - timedelta(days=1)).isoformat()
        self.promocion(productos=[self.id], valor="90", fecha_inicio=ayer, fecha_fin=ayer)
        menor = self.promocion(productos=[self.id])
        mayor = self.promocion(productos=[self.id], tipo="monto_fijo", valor="0.50")
        venta = self.vender(self.id, "2")
        self.assertEqual((venta["descuento"], venta["subtotal"], venta["iva"], venta["total"]),
                         ("1.00", "3.00", "0.45", "3.45"))
        for promocion in (menor, mayor):
            self.pedir("PATCH", f"/api/promociones/{promocion['id']}/estado", 200, self.admin,
                       json={"activa": False})
        self.assertEqual(self.vender(self.id)["descuento"], "0.00")
        self.pedir("POST", "/api/promociones", 403, json={})

    def test_ventas_en_espera(self):
        linea = {"detalles": [{"producto_id": self.id, "cantidad": "1"}]}
        ventas = [self.pedir("POST", "/api/ventas/espera", 201, json=linea) for _ in range(5)]
        self.pedir("POST", "/api/ventas/espera", 409, json=linea)
        self.assertEqual(self.stock(), 10)
        self.pedir("PATCH", f"{self.caja}/{self.sesion}/arqueo", 409)
        primera = f"/api/ventas/{ventas[0]['id']}"
        self.pedir("GET", f"{primera}/ticket", 409)
        self.pedir("PATCH", f"{primera}/anular", 409, self.admin)
        self.abrir(self.cajero2)
        self.pedir("POST", f"{primera}/cobro", 403, self.cajero2, json={})

        cobrada = self.pedir("POST", f"{primera}/cobro", 200, json={
            "detalles": [{"producto_id": self.id, "cantidad": "3"}],
        })
        self.assertEqual((cobrada["estado"], cobrada["total"]), ("completada", "6.90"))
        self.assertEqual(len(cobrada["detalles"]), 1)
        self.assertEqual(cobrada["factura"]["estado"], "pendiente")
        self.assertEqual(self.stock(), 7)
        self.pedir("POST", f"{primera}/cobro", 409, json={})
        self.pedir("POST", f"/api/ventas/{ventas[1]['id']}/cobro", 200, json={})
        for venta in ventas[2:]:
            self.pedir("PATCH", f"/api/ventas/{venta['id']}/cancelar", 200)
        self.assertEqual(self.stock(), 6)
        self.pedir("PATCH", f"{self.caja}/{self.sesion}/arqueo", 200)


class FacturacionTest(BaseSdd):
    url = "/api/facturacion/comprobantes"

    def setUp(self):
        super().setUp()
        self.id = self.producto()
        self.abrir()

    def comprobantes(self, **params):
        return self.pedir("GET", self.url, 200, self.admin, params=params)

    def procesar(self):
        return self.pedir("POST", f"{self.url}/procesar", 200, self.admin)["procesados"]

    def test_clave_de_acceso_y_xml(self):
        # Ejemplo de módulo 11 resuelto a mano: 1*4 + 2*3 + 3*2 = 16; 11 - 5 = 6.
        self.assertEqual(digito_modulo_11("123"), "6")
        venta = self.vender(self.id)
        clave = venta["factura"]["clave_acceso"]
        self.assertRegex(clave, r"^\d{49}$")
        self.assertEqual(digito_modulo_11(clave[:-1]), clave[-1])
        self.assertEqual(venta["factura"]["numeracion"], "001-001-000000001")
        self.assertEqual(self.vender(self.id)["factura"]["numeracion"], "001-001-000000002")
        xml = self.api.get(f"{self.url}/{venta['factura']['id']}/xml", auth=self.admin)
        raiz = fromstring(xml.content)
        self.assertEqual(raiz.findtext("infoTributaria/claveAcceso"), clave)
        self.assertEqual(raiz.findtext("infoFactura/importeTotal"), "2.30")
        self.pedir("GET", self.url, 403)
        with Session(self.engine) as session:
            guardado = session.execute(text("SELECT xml FROM comprobantes_electronicos")).scalar()
        self.assertNotIn(clave, guardado)

    def test_envio_y_nota_de_credito(self):
        venta = self.vender(self.id)
        anular = f"/api/ventas/{venta['id']}/anular"
        self.pedir("PATCH", anular, 403)
        self.pedir("PATCH", anular, 200, self.admin, json={"motivo": "Producto dañado"})
        nota, factura = self.comprobantes()
        self.assertEqual((nota["tipo"], nota["origen_id"]), ("nota_credito", factura["id"]))
        self.assertEqual(self.eventos("venta_anulada")[0]["valor_nuevo"], "Producto dañado")
        self.assertEqual(self.procesar(), 2)
        self.assertEqual({c["estado"] for c in self.comprobantes()}, {"autorizado"})
        self.assertIn("SIMULACIÓN", self.comprobantes()[0]["mensaje"])
        self.assertEqual(self.procesar(), 0)
        ticket = self.api.get(f"/api/ventas/{venta['id']}/ticket", auth=self.cajero)
        self.assertTrue(ticket.content.startswith(b"%PDF-"))

    def test_sin_sri_la_venta_sigue_y_se_reintenta(self):
        venta = self.vender(self.id)
        with patch.object(SriSimulado, "enviar", side_effect=SriNoDisponible("Sin conexión")):
            self.assertEqual(self.procesar(), 1)
            self.assertEqual(self.procesar(), 0)  # espera cinco minutos
        self.assertEqual(self.comprobantes(estado="pendiente")[0]["mensaje"], "Sin conexión")
        with Session(self.engine) as session:
            tarea = session.query(OutboxModel).one()
            self.assertEqual(tarea.intentos, 1)
            tarea.proximo_intento -= timedelta(minutes=5)
            session.get(ComprobanteModel, venta["factura"]["id"]).fecha_emision -= timedelta(days=2)
            session.commit()
        self.assertEqual(len(self.comprobantes(atrasados=True)), 1)
        self.assertEqual(self.procesar(), 1)
        self.assertEqual(self.comprobantes(atrasados=True), [])

    def test_fallo_al_facturar_revierte_la_venta(self):
        with patch.object(FacturacionServicio, "emitir_factura", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.vender(self.id)
        self.assertEqual(self.stock(), 10)
        self.assertEqual(self.pedir("GET", "/api/ventas", 200), [])


class ClientesSddTest(BaseSdd):
    url = "/api/clientes"

    def test_cifrado_consentimiento_e_historial(self):
        self.assertEqual(self.api.get(self.url).status_code, 401)
        self.pedir("GET", self.url, 403, self.bodega)
        self.pedir("POST", self.url, 422, json={**CLIENTE, "consentimiento": False})
        cliente = self.pedir("POST", self.url, 201, json=CLIENTE)
        self.assertEqual(cliente["tipo_documento"], "cedula")
        self.assertIsNotNone(cliente["fecha_consentimiento"])
        with Session(self.engine) as session:
            fila = str(session.execute(text("SELECT * FROM clientes")).one())
        for dato in ("0102030405", "Ana", "ana@example.com", "0991234567", "Solano"):
            self.assertNotIn(dato, fila)

        producto = self.producto()
        self.abrir()
        venta = self.vender(producto, cliente_id=cliente["id"])
        detalle = f"{self.url}/{cliente['id']}"
        historial = self.pedir("GET", f"{detalle}/ventas", 200)
        self.assertEqual([v["id"] for v in historial], [venta["id"]])
        self.assertEqual(self.eventos("cliente_consultado")[0]["entidad_id"], str(cliente["id"]))
        self.assertIsNone(self.eventos("cliente_registrado")[0]["valor_nuevo"])

        hoy = datetime.now(UTC).date().isoformat()
        mejores = self.pedir("GET", "/api/reportes/clientes", 200, self.admin,
                             params={"desde": hoy, "hasta": hoy})
        self.assertEqual((mejores[0]["nombres"], mejores[0]["total"]), ("Ana Pérez", "2.30"))

        self.pedir("POST", f"{detalle}/anonimizacion", 403)
        anonimo = self.pedir("POST", f"{detalle}/anonimizacion", 200, self.admin)
        self.assertEqual((anonimo["nombres"], anonimo["activo"]), ("ANONIMIZADO", False))
        self.pedir("PUT", detalle, 409, json=CLIENTE)
        self.assertEqual(len(self.pedir("GET", f"{detalle}/ventas", 200)), 1)
        self.pedir("POST", self.url, 201, json=CLIENTE)

    def test_pasaporte(self):
        datos = {**CLIENTE, "identificacion": "ab123456"}
        self.pedir("POST", self.url, 422, json=datos)
        cliente = self.pedir("POST", self.url, 201, json={
            **datos, "tipo_documento": "pasaporte", "fecha_nacimiento": "2000-01-31",
        })
        self.assertEqual((cliente["identificacion"], cliente["fecha_nacimiento"]),
                         ("AB123456", "2000-01-31"))
        self.pedir("POST", self.url, 422, json={
            **CLIENTE, "fecha_nacimiento": (date.today() + timedelta(days=1)).isoformat(),
        })


class AccesoTest(BaseSdd):
    def test_proveedores_y_pedidos_exigen_perfil(self):
        for url in ("/api/proveedores", "/api/pedidos-proveedor"):
            with self.subTest(url=url):
                self.assertEqual(self.api.get(url).status_code, 401)
                self.pedir("GET", url, 403)
                self.pedir("GET", url, 200, self.bodega)

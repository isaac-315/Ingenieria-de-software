from datetime import date
from decimal import Decimal

from app.application.configuracion.bitacora import registrar_evento
from app.domain.reportes.reglas import validar_periodo
from app.domain.ventas.reglas import redondear_dinero
from app.integration.reportes.exportador_csv import generar_csv
from app.persistence.reportes.repositorio import ReporteRepositorio


CERO = Decimal("0.00")


class ReporteServicio:
    def __init__(self, repositorio: ReporteRepositorio):
        self.repo = repositorio

    def resumen_ventas(self, desde: date, hasta: date) -> dict:
        validar_periodo(desde, hasta)
        totales = self.repo.totales_ventas(desde, hasta)
        total = totales.total or CERO
        return {
            "desde": desde,
            "hasta": hasta,
            "cantidad": totales.cantidad,
            "anuladas": self.repo.contar_anuladas(desde, hasta),
            "subtotal": totales.subtotal or CERO,
            "descuento": totales.descuento or CERO,
            "iva": totales.iva or CERO,
            "total": total,
            "ticket_promedio": (
                redondear_dinero(total / totales.cantidad) if totales.cantidad else CERO
            ),
            "por_metodo_pago": self.repo.ventas_por_metodo(desde, hasta),
        }

    def mejores_clientes(self, desde: date, hasta: date, limite: int, usuario_id: int):
        validar_periodo(desde, hasta)
        registrar_evento(
            self.repo.db, usuario_id, "reporte_clientes", "reporte", nuevo=f"{desde} a {hasta}"
        )
        return self.repo.mejores_clientes(desde, hasta, limite)

    def exportar_ventas(self, desde: date, hasta: date, usuario_id: int) -> bytes:
        validar_periodo(desde, hasta)
        registrar_evento(
            self.repo.db, usuario_id, "ventas_exportadas", "reporte", nuevo=f"{desde} a {hasta}"
        )
        return generar_csv(
            ("comprobante", "fecha", "estado", "metodo_pago", "cliente_id", "usuario_id",
             "subtotal", "descuento", "iva", "total"),
            (
                (v.numero_comprobante, v.fecha.isoformat(), v.estado, v.metodo_pago, v.cliente_id,
                 v.usuario_id, v.subtotal, v.descuento, v.iva, v.total)
                for v in self.repo.ventas(desde, hasta)
            ),
        )

    def productos_mas_vendidos(self, desde: date, hasta: date, limite: int):
        validar_periodo(desde, hasta)
        return self.repo.productos_mas_vendidos(desde, hasta, limite)

    def inventario_valorizado(self) -> dict:
        productos = [
            {
                "producto_id": p.id, "codigo": p.codigo, "descripcion": p.descripcion,
                "stock": p.stock, "costo": p.costo, "valor": redondear_dinero(p.stock * p.costo),
                "bajo_minimo": p.stock <= p.minimo,
            }
            for p in self.repo.productos()
        ]
        return {
            "valor_total": sum((p["valor"] for p in productos), CERO),
            "productos_bajo_minimo": sum(p["bajo_minimo"] for p in productos),
            "productos": productos,
        }

    def cierres_caja(self, desde: date, hasta: date):
        validar_periodo(desde, hasta)
        return self.repo.cierres(desde, hasta)

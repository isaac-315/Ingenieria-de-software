from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.ventas.reglas import EstadoVenta
from app.persistence.caja.models import CierreCajaModel, SesionCajaModel
from app.persistence.clientes.models import ClienteModel
from app.persistence.inventario.models import Producto
from app.persistence.ventas.models import DetalleVentaModel, PagoModel, VentaModel


def _en_periodo(columna, desde: date, hasta: date):
    """Días en UTC, igual que los filtros del módulo de ventas."""
    inicio = datetime.combine(desde, time.min, tzinfo=UTC)
    fin = datetime.combine(hasta + timedelta(days=1), time.min, tzinfo=UTC)
    return (columna >= inicio, columna < fin)


class ReporteRepositorio:
    """Consultas de solo lectura."""

    def __init__(self, db: Session):
        self.db = db

    def totales_ventas(self, desde: date, hasta: date):
        return self.db.execute(
            select(
                func.count().label("cantidad"),
                func.sum(VentaModel.subtotal).label("subtotal"),
                func.sum(VentaModel.descuento).label("descuento"),
                func.sum(VentaModel.iva).label("iva"),
                func.sum(VentaModel.total).label("total"),
            ).where(
                VentaModel.estado == EstadoVenta.COMPLETADA,
                *_en_periodo(VentaModel.fecha, desde, hasta),
            )
        ).one()

    def ventas_por_metodo(self, desde: date, hasta: date):
        """Se calcula con los pagos porque una venta puede combinar varios métodos."""
        return self.db.execute(
            select(
                PagoModel.metodo.label("metodo_pago"),
                func.count().label("pagos"),
                func.sum(PagoModel.valor).label("total"),
            )
            .join(VentaModel, VentaModel.id == PagoModel.venta_id)
            .where(
                VentaModel.estado == EstadoVenta.COMPLETADA,
                *_en_periodo(VentaModel.fecha, desde, hasta),
            )
            .group_by(PagoModel.metodo)
            .order_by(PagoModel.metodo)
        ).all()

    def mejores_clientes(self, desde: date, hasta: date, limite: int):
        total = func.sum(VentaModel.total)
        totales = (
            select(VentaModel.cliente_id, func.count().label("compras"), total.label("total"))
            .where(
                VentaModel.cliente_id.is_not(None),
                VentaModel.estado == EstadoVenta.COMPLETADA,
                *_en_periodo(VentaModel.fecha, desde, hasta),
            )
            .group_by(VentaModel.cliente_id)
            .order_by(total.desc(), VentaModel.cliente_id)
            .limit(limite)
            .subquery()
        )
        return self.db.execute(
            select(totales.c.cliente_id, ClienteModel.nombres, totales.c.compras, totales.c.total)
            .join(ClienteModel, ClienteModel.id == totales.c.cliente_id)
            .order_by(totales.c.total.desc(), totales.c.cliente_id)
        ).all()

    def contar_anuladas(self, desde: date, hasta: date) -> int:
        return self.db.scalar(
            select(func.count()).select_from(VentaModel).where(
                VentaModel.estado == EstadoVenta.ANULADA,
                *_en_periodo(VentaModel.fecha, desde, hasta),
            )
        )

    def ventas(self, desde: date, hasta: date) -> list[VentaModel]:
        return list(self.db.scalars(
            select(VentaModel)
            .where(
                VentaModel.estado.in_((EstadoVenta.COMPLETADA, EstadoVenta.ANULADA)),
                *_en_periodo(VentaModel.fecha, desde, hasta),
            )
            .order_by(VentaModel.fecha, VentaModel.id)
        ))

    def productos_mas_vendidos(self, desde: date, hasta: date, limite: int):
        cantidad = func.sum(DetalleVentaModel.cantidad)
        return self.db.execute(
            select(
                Producto.id.label("producto_id"), Producto.codigo, Producto.descripcion,
                cantidad.label("cantidad"),
                func.sum(DetalleVentaModel.subtotal).label("importe"),
            )
            .join(DetalleVentaModel, DetalleVentaModel.producto_id == Producto.id)
            .join(VentaModel, VentaModel.id == DetalleVentaModel.venta_id)
            .where(
                VentaModel.estado == EstadoVenta.COMPLETADA,
                *_en_periodo(VentaModel.fecha, desde, hasta),
            )
            .group_by(Producto.id, Producto.codigo, Producto.descripcion)
            .order_by(cantidad.desc(), Producto.id)
            .limit(limite)
        ).all()

    def productos(self) -> list[Producto]:
        return list(self.db.scalars(select(Producto).order_by(Producto.id)))

    def cierres(self, desde: date, hasta: date):
        return self.db.execute(
            select(
                CierreCajaModel.id, CierreCajaModel.sesion_id, SesionCajaModel.usuario_id,
                SesionCajaModel.estado, CierreCajaModel.fecha, CierreCajaModel.efectivo_esperado,
                CierreCajaModel.efectivo_contado, CierreCajaModel.diferencia,
            )
            .join(SesionCajaModel, SesionCajaModel.id == CierreCajaModel.sesion_id)
            .where(*_en_periodo(CierreCajaModel.fecha, desde, hasta))
            .order_by(CierreCajaModel.id)
        ).all()

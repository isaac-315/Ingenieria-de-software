from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.persistence.database import Base
from app.persistence.ventas.comprobantes import ComprobanteModel


class VentaModel(Base):
    __tablename__ = "ventas"
    __table_args__ = (
        UniqueConstraint("numero_comprobante", name="uq_ventas_numero_comprobante"),
        CheckConstraint("subtotal >= 0 AND iva >= 0 AND total >= 0", name="ck_ventas_totales"),
        CheckConstraint(
            "estado IN ('en_espera', 'completada', 'cancelada', 'anulada')", name="ck_ventas_estado"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    numero_comprobante: Mapped[str] = mapped_column(String(40))
    cliente_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("clientes.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"), index=True)
    sesion_caja_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("sesiones_caja.id"), index=True
    )
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    descuento: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    iva: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    metodo_pago: Mapped[str] = mapped_column(String(30))
    estado: Mapped[str] = mapped_column(String(20))

    detalles: Mapped[list["DetalleVentaModel"]] = relationship(
        order_by="DetalleVentaModel.id",
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    pagos: Mapped[list["PagoModel"]] = relationship(order_by="PagoModel.id", lazy="selectin")
    factura: Mapped[ComprobanteModel | None] = relationship(viewonly=True, lazy="selectin")


class DetalleVentaModel(Base):
    __tablename__ = "detalles_venta"
    __table_args__ = (
        CheckConstraint(
            "cantidad > 0 AND precio_unitario >= 0 AND subtotal >= 0",
            name="ck_detalles_venta_importes",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    venta_id: Mapped[int] = mapped_column(Integer, ForeignKey("ventas.id"), index=True)
    producto_id: Mapped[int] = mapped_column(Integer, ForeignKey("productos.id"), index=True)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    descuento: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    tarifa_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2))


class PagoModel(Base):
    """Nunca guarda el número completo de la tarjeta."""

    __tablename__ = "pagos"
    __table_args__ = (
        CheckConstraint("valor >= 0 AND vuelto >= 0", name="ck_pagos_valor"),
        CheckConstraint(
            "metodo IN ('efectivo', 'tarjeta', 'transferencia')", name="ck_pagos_metodo"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    venta_id: Mapped[int] = mapped_column(Integer, ForeignKey("ventas.id"), index=True)
    metodo: Mapped[str] = mapped_column(String(20))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    vuelto: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    ultimos_digitos: Mapped[str | None] = mapped_column(String(4))
    referencia: Mapped[str | None] = mapped_column(String(100))
    numero_aprobacion: Mapped[str | None] = mapped_column(String(12))

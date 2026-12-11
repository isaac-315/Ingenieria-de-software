from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.persistence.database import Base


class PedidoModel(Base):
    __tablename__ = "pedidos_proveedor"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    proveedor_id: Mapped[int] = mapped_column(Integer, ForeignKey("proveedores.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(24))
    detalles: Mapped[list["DetallePedidoModel"]] = relationship(order_by="DetallePedidoModel.id", lazy="selectin")
    facturas: Mapped[list["FacturaProveedorModel"]] = relationship(order_by="FacturaProveedorModel.id", lazy="selectin")


class DetallePedidoModel(Base):
    __tablename__ = "detalles_pedido"
    __table_args__ = (
        CheckConstraint("cantidad > 0 AND recibida >= 0 AND recibida <= cantidad AND costo_unitario >= 0", name="ck_detalles_pedido_importes"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pedido_id: Mapped[int] = mapped_column(Integer, ForeignKey("pedidos_proveedor.id"), index=True)
    producto: Mapped[str] = mapped_column(String(100))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    recibida: Mapped[Decimal] = mapped_column(Numeric(12, 3))


class FacturaProveedorModel(Base):
    __tablename__ = "facturas_proveedor"
    __table_args__ = (
        UniqueConstraint("pedido_id", "numero", name="uq_facturas_pedido_numero"),
        CheckConstraint("valor > 0", name="ck_facturas_proveedor_valor"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pedido_id: Mapped[int] = mapped_column(Integer, ForeignKey("pedidos_proveedor.id"), index=True)
    numero: Mapped[str] = mapped_column(String(60))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    vencimiento: Mapped[date] = mapped_column(Date)
    pagada: Mapped[bool] = mapped_column(Boolean)

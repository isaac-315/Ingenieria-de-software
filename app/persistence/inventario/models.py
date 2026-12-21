from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), unique=True)
    descripcion: Mapped[str] = mapped_column(String(200))


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(40), unique=True)
    descripcion: Mapped[str] = mapped_column(String(100))
    unidad: Mapped[str] = mapped_column(String(30))
    codigo_barras: Mapped[str] = mapped_column(String(64), unique=True)
    formato: Mapped[str] = mapped_column(String(8))
    perecible: Mapped[bool] = mapped_column(Boolean)
    precio: Mapped[Decimal] = mapped_column(Numeric(14,2))
    costo: Mapped[Decimal] = mapped_column(Numeric(18,6))
    stock: Mapped[Decimal] = mapped_column(Numeric(15,3))
    minimo: Mapped[Decimal] = mapped_column(Numeric(15,3))
    tarifa_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    categoria_id: Mapped[int | None] = mapped_column(ForeignKey("categorias.id"), index=True)
    proveedor_id: Mapped[int | None] = mapped_column(ForeignKey("proveedores.id"), index=True)


class Movimiento(Base):
    __tablename__ = "inventario_movimientos"

    id: Mapped[int] = mapped_column(primary_key=True)
    producto_id: Mapped[int] = mapped_column(Integer, ForeignKey("productos.id"))
    tipo: Mapped[str] = mapped_column(String(20))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(15,3))
    previo: Mapped[Decimal] = mapped_column(Numeric(15,3))
    resultante: Mapped[Decimal] = mapped_column(Numeric(15,3))
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    autorizador_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"))
    documento: Mapped[str] = mapped_column(String(100))
    motivo: Mapped[str | None] = mapped_column(String(250))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Recepcion(Base):
    __tablename__ = "inventario_recepciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    referencia: Mapped[str] = mapped_column(String(100), unique=True)
    proveedor_id: Mapped[int] = mapped_column(Integer, ForeignKey("proveedores.id"))
    pedido_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pedidos_proveedor.id"))
    factura: Mapped[str] = mapped_column(String(60))
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Lote(Base):
    __tablename__ = "inventario_lotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    recepcion_id: Mapped[int] = mapped_column(Integer, ForeignKey("inventario_recepciones.id"))
    producto_id: Mapped[int] = mapped_column(Integer, ForeignKey("productos.id"))
    lote: Mapped[str] = mapped_column(String(60))
    caducidad: Mapped[date | None] = mapped_column(Date)
    ubicacion: Mapped[str] = mapped_column(String(100))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(15,3))
    costo: Mapped[Decimal] = mapped_column(Numeric(14,2))


class Precio(Base):
    __tablename__ = "inventario_precios"

    id: Mapped[int] = mapped_column(primary_key=True)
    producto_id: Mapped[int] = mapped_column(Integer, ForeignKey("productos.id"))
    anterior: Mapped[Decimal] = mapped_column(Numeric(14,2))
    precio: Mapped[Decimal] = mapped_column(Numeric(14,2))
    fecha: Mapped[date] = mapped_column(Date)
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))


class Alerta(Base):
    __tablename__ = "inventario_alertas"

    id: Mapped[int] = mapped_column(primary_key=True)
    movimiento_id: Mapped[int] = mapped_column(Integer, ForeignKey("inventario_movimientos.id"), unique=True)
    enviada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

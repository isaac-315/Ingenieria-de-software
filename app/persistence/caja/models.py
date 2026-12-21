from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.persistence.database import Base


EN_USO = text("estado IN ('abierta', 'en_arqueo')")


class SesionCajaModel(Base):
    __tablename__ = "sesiones_caja"
    __table_args__ = (
        CheckConstraint("fondo_inicial >= 0", name="ck_sesiones_caja_fondo"),
        CheckConstraint(
            "estado IN ('abierta', 'en_arqueo', 'pendiente_autorizacion', 'cerrada')",
            name="ck_sesiones_caja_estado",
        ),
        # Un cajero solo puede tener una sesión en uso, incluso con peticiones simultáneas.
        Index(
            "uq_sesiones_caja_usuario_en_uso", "usuario_id", unique=True,
            postgresql_where=EN_USO, sqlite_where=EN_USO,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    fondo_inicial: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    estado: Mapped[str] = mapped_column(String(25))
    apertura: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    cierre: Mapped["CierreCajaModel | None"] = relationship(back_populates="sesion")


class MovimientoCajaModel(Base):
    __tablename__ = "movimientos_caja"
    __table_args__ = (
        CheckConstraint("monto >= 0", name="ck_movimientos_caja_monto"),
        CheckConstraint(
            "tipo IN ('venta', 'anulacion', 'ingreso', 'egreso')", name="ck_movimientos_caja_tipo"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sesion_id: Mapped[int] = mapped_column(Integer, ForeignKey("sesiones_caja.id"), index=True)
    venta_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("ventas.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    tipo: Mapped[str] = mapped_column(String(20))
    metodo_pago: Mapped[str] = mapped_column(String(30))
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    motivo: Mapped[str] = mapped_column(String(250))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CierreCajaModel(Base):
    """El id identifica al informe numerado de cierre."""

    __tablename__ = "cierres_caja"

    id: Mapped[int] = mapped_column(primary_key=True)
    sesion_id: Mapped[int] = mapped_column(Integer, ForeignKey("sesiones_caja.id"), unique=True)
    efectivo_esperado: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    efectivo_contado: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    diferencia: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    conteo: Mapped[list] = mapped_column(JSON)
    observacion: Mapped[str | None] = mapped_column(String(250))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    autorizador_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"))
    autorizacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    sesion: Mapped[SesionCajaModel] = relationship(back_populates="cierre")

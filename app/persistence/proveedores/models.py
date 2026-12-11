from sqlalchemy import Boolean, CheckConstraint, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class ProveedorModel(Base):
    __tablename__ = "proveedores"
    __table_args__ = (
        UniqueConstraint("ruc", name="uq_proveedores_ruc"),
        CheckConstraint("length(ruc) = 13", name="ck_proveedores_ruc_longitud"),
        CheckConstraint("condicion_pago IN (0, 8, 15, 30)", name="ck_proveedores_pago"),
        CheckConstraint("dias_entrega >= 0", name="ck_proveedores_entrega"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    razon_social: Mapped[str] = mapped_column(String(150))
    ruc: Mapped[str] = mapped_column(String(13))
    persona_contacto: Mapped[str] = mapped_column(String(100))
    telefono: Mapped[str] = mapped_column(String(30))
    correo: Mapped[str] = mapped_column(String(150))
    direccion: Mapped[str] = mapped_column(String(250))
    condicion_pago: Mapped[int] = mapped_column(Integer)
    dias_entrega: Mapped[int] = mapped_column(Integer)
    productos_suministrados: Mapped[list[str]] = mapped_column(JSON)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)

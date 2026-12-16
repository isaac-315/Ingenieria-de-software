from sqlalchemy import Boolean, CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.database import Base


class ClienteModel(Base):
    __tablename__ = "clientes"
    __table_args__ = (
        UniqueConstraint("identificacion", name="uq_clientes_identificacion"),
        CheckConstraint(
            "length(identificacion) IN (10, 13)",
            name="ck_clientes_identificacion_longitud",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    identificacion: Mapped[str] = mapped_column(String(13))
    nombres: Mapped[str] = mapped_column(String(150))
    correo: Mapped[str] = mapped_column(String(150))
    telefono: Mapped[str] = mapped_column(String(30))
    direccion: Mapped[str] = mapped_column(String(250))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)

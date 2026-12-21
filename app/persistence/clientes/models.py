from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.persistence.cifrado import TextoCifrado, huella
from app.persistence.database import Base


class ClienteModel(Base):
    """Los datos personales se guardan cifrados; la huella permite buscar por documento."""

    __tablename__ = "clientes"
    __table_args__ = (
        UniqueConstraint("tipo_documento", "documento_huella", name="uq_clientes_documento"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo_documento: Mapped[str] = mapped_column(String(20))
    identificacion: Mapped[str] = mapped_column(TextoCifrado)
    documento_huella: Mapped[str] = mapped_column(String(64), index=True)
    nombres: Mapped[str] = mapped_column(TextoCifrado)
    correo: Mapped[str] = mapped_column(TextoCifrado)
    telefono: Mapped[str] = mapped_column(TextoCifrado)
    direccion: Mapped[str] = mapped_column(TextoCifrado)
    fecha_nacimiento: Mapped[str | None] = mapped_column(TextoCifrado)
    # Es nula solo en clientes registrados antes de exigir el consentimiento.
    fecha_consentimiento: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    usuario_consentimiento_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    anonimizado: Mapped[bool] = mapped_column(Boolean, default=False)

    @validates("identificacion")
    def _actualizar_huella(self, _, valor: str) -> str:
        self.documento_huella = huella(valor)
        return valor

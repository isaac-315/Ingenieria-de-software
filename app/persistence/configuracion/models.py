
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.persistence.database import Base


class PerfilModel(Base):
    __tablename__ = "perfiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    descripcion: Mapped[str] = mapped_column(String(200), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)

    usuarios: Mapped[list["UsuarioModel"]] = relationship(
        back_populates="perfil"
    )


class UsuarioModel(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    correo: Mapped[str] = mapped_column(
        String(150), unique=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    perfil_id: Mapped[int] = mapped_column(
        ForeignKey("perfiles.id"), nullable=False
    )
    activo: Mapped[bool] = mapped_column(Boolean, default=True)

    perfil: Mapped["PerfilModel"] = relationship(
        back_populates="usuarios"
    )


class ParametroModel(Base):
    __tablename__ = "parametros"

    clave: Mapped[str] = mapped_column(String(50), primary_key=True)
    valor: Mapped[str] = mapped_column(String(300))
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class BitacoraModel(Base):
    """Registro de auditoría: solo admite inserciones."""

    __tablename__ = "bitacora"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    evento: Mapped[str] = mapped_column(String(60), index=True)
    entidad: Mapped[str] = mapped_column(String(40))
    entidad_id: Mapped[str | None] = mapped_column(String(50))
    valor_anterior: Mapped[str | None] = mapped_column(Text)
    valor_nuevo: Mapped[str | None] = mapped_column(Text)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


@event.listens_for(BitacoraModel, "before_update")
@event.listens_for(BitacoraModel, "before_delete")
def _bitacora_inmutable(mapper, connection, target):
    raise RuntimeError("La bitácora no se puede modificar ni borrar")

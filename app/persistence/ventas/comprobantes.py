from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.domain.ventas.facturacion import EstadoComprobante
from app.persistence.cifrado import TextoCifrado
from app.persistence.database import Base


class ComprobanteModel(Base):
    """La factura apunta a su venta; la nota de crédito, a la factura que corrige."""

    __tablename__ = "comprobantes_electronicos"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendiente', 'autorizado', 'no_autorizado')", name="ck_comprobantes_estado"
        ),
        CheckConstraint(
            "(tipo = 'factura' AND venta_id IS NOT NULL AND origen_id IS NULL) OR "
            "(tipo = 'nota_credito' AND venta_id IS NULL AND origen_id IS NOT NULL)",
            name="ck_comprobantes_origen",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(20))
    venta_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id"), unique=True)
    origen_id: Mapped[int | None] = mapped_column(
        ForeignKey("comprobantes_electronicos.id"), unique=True
    )
    numeracion: Mapped[str] = mapped_column(String(17))
    clave_acceso: Mapped[str] = mapped_column(String(49), unique=True)
    # Contiene los datos del comprador, por eso se cifra.
    xml: Mapped[str] = mapped_column(TextoCifrado)
    estado: Mapped[str] = mapped_column(String(20), index=True)
    fecha_emision: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_autorizacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    numero_autorizacion: Mapped[str | None] = mapped_column(String(49))
    mensaje: Mapped[str | None] = mapped_column(String(300))

    origen: Mapped["ComprobanteModel | None"] = relationship(remote_side=[id])


class OutboxModel(Base):
    """Cola persistente: la tarea de envío se guarda en la misma transacción que la venta."""

    __tablename__ = "outbox"

    id: Mapped[int] = mapped_column(primary_key=True)
    comprobante_id: Mapped[int] = mapped_column(
        ForeignKey("comprobantes_electronicos.id"), unique=True
    )
    estado: Mapped[str] = mapped_column(String(20))
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    intentos: Mapped[int] = mapped_column(Integer)
    proximo_intento: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    comprobante: Mapped[ComprobanteModel] = relationship()


class SecuenciaModel(Base):
    __tablename__ = "secuencias_comprobante"

    serie: Mapped[str] = mapped_column(String(30), primary_key=True)
    ultimo: Mapped[int] = mapped_column(Integer)


class ComprobanteRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def siguiente_secuencial(self, serie: str) -> int:
        """Bloquea la serie hasta el fin de la transacción para no repetir ni saltar números."""
        consulta = (
            select(SecuenciaModel).where(SecuenciaModel.serie == serie)
            .with_for_update().execution_options(populate_existing=True)
        )
        secuencia = self.db.scalar(consulta)
        if secuencia is None:
            try:
                with self.db.begin_nested():
                    self.guardar(SecuenciaModel(serie=serie, ultimo=0))
            except IntegrityError:
                pass  # Otra venta acaba de crear la serie.
            secuencia = self.db.scalars(consulta).one()
        secuencia.ultimo += 1
        self.guardar(secuencia)
        return secuencia.ultimo

    def buscar(self, comprobante_id: int) -> ComprobanteModel | None:
        return self.db.get(ComprobanteModel, comprobante_id)

    def factura(self, venta_id: int) -> ComprobanteModel | None:
        return self.db.scalar(select(ComprobanteModel).where(ComprobanteModel.venta_id == venta_id))

    def listar(
        self, estado: str | None = None, emitidos_antes: datetime | None = None,
        limite: int = 50, desplazamiento: int = 0,
    ) -> list[ComprobanteModel]:
        consulta = select(ComprobanteModel).order_by(ComprobanteModel.id.desc())
        if estado is not None:
            consulta = consulta.where(ComprobanteModel.estado == estado)
        if emitidos_antes is not None:
            consulta = consulta.where(
                ComprobanteModel.estado == EstadoComprobante.PENDIENTE,
                ComprobanteModel.fecha_emision < emitidos_antes,
            )
        return list(self.db.scalars(consulta.offset(desplazamiento).limit(limite)))

    def siguiente_tarea(self, ahora: datetime) -> OutboxModel | None:
        """SKIP LOCKED permite varios procesos sin enviar dos veces el mismo comprobante."""
        return self.db.scalar(
            select(OutboxModel)
            .where(OutboxModel.estado == "pendiente", OutboxModel.proximo_intento <= ahora)
            .order_by(OutboxModel.id).limit(1).with_for_update(skip_locked=True)
        )

    def guardar(self, *registros) -> None:
        self.db.add_all(registros)
        self.db.flush()

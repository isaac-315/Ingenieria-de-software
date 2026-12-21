from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Column, Date, ForeignKey, Numeric, String, Table, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.persistence.database import Base
from app.persistence.inventario.models import Categoria, Producto


promocion_producto = Table(
    "promocion_producto", Base.metadata,
    Column("promocion_id", ForeignKey("promociones.id"), primary_key=True),
    Column("producto_id", ForeignKey("productos.id"), primary_key=True),
)
promocion_categoria = Table(
    "promocion_categoria", Base.metadata,
    Column("promocion_id", ForeignKey("promociones.id"), primary_key=True),
    Column("categoria_id", ForeignKey("categorias.id"), primary_key=True),
)


class PromocionModel(Base):
    __tablename__ = "promociones"
    __table_args__ = (
        CheckConstraint("fecha_inicio <= fecha_fin", name="ck_promociones_vigencia"),
        CheckConstraint(
            "valor > 0 AND (tipo = 'monto_fijo' OR (tipo = 'porcentaje' AND valor <= 100))",
            name="ck_promociones_valor",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    tipo: Mapped[str] = mapped_column(String(20))
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    fecha_inicio: Mapped[date] = mapped_column(Date)
    fecha_fin: Mapped[date] = mapped_column(Date)
    activa: Mapped[bool] = mapped_column(Boolean)

    productos: Mapped[list[Producto]] = relationship(secondary=promocion_producto, lazy="selectin")
    categorias: Mapped[list[Categoria]] = relationship(
        secondary=promocion_categoria, lazy="selectin"
    )


class PromocionRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def buscar(self, promocion_id: int) -> PromocionModel | None:
        return self.db.get(PromocionModel, promocion_id)

    def listar(self, vigentes_en: date | None = None) -> list[PromocionModel]:
        consulta = select(PromocionModel).order_by(PromocionModel.id)
        if vigentes_en is not None:
            consulta = consulta.where(
                PromocionModel.activa,
                PromocionModel.fecha_inicio <= vigentes_en,
                PromocionModel.fecha_fin >= vigentes_en,
            )
        return list(self.db.scalars(consulta))

    def seleccionar(self, modelo, ids: list[int]) -> list:
        return list(self.db.scalars(select(modelo).where(modelo.id.in_(ids)))) if ids else []

    def guardar(self, *registros) -> None:
        self.db.add_all(registros)
        self.db.flush()

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.ventas.models import VentaModel


class VentaRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def buscar(self, venta_id: int, bloquear: bool = False) -> VentaModel | None:
        consulta = select(VentaModel).where(VentaModel.id == venta_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.db.scalar(consulta)

    def buscar_por_comprobante(self, numero_comprobante: str) -> VentaModel | None:
        consulta = select(VentaModel).where(VentaModel.numero_comprobante == numero_comprobante)
        return self.db.scalar(consulta)

    def listar(
        self,
        fecha: date | None = None,
        desde: date | None = None,
        hasta: date | None = None,
        cliente_id: int | None = None,
        estado: str | None = None,
        limite: int = 50,
        desplazamiento: int = 0,
    ) -> list[VentaModel]:
        consulta = select(VentaModel).order_by(VentaModel.fecha.desc(), VentaModel.id.desc())
        if fecha is not None:
            inicio = datetime.combine(fecha, time.min, tzinfo=UTC)
            fin = datetime.combine(fecha + timedelta(days=1), time.min, tzinfo=UTC)
            consulta = consulta.where(VentaModel.fecha >= inicio, VentaModel.fecha < fin)
        if desde is not None:
            inicio = datetime.combine(desde, time.min, tzinfo=UTC)
            consulta = consulta.where(VentaModel.fecha >= inicio)
        if hasta is not None:
            fin = datetime.combine(hasta + timedelta(days=1), time.min, tzinfo=UTC)
            consulta = consulta.where(VentaModel.fecha < fin)
        if cliente_id is not None:
            consulta = consulta.where(VentaModel.cliente_id == cliente_id)
        if estado is not None:
            consulta = consulta.where(VentaModel.estado == estado)
        return list(self.db.scalars(consulta.offset(desplazamiento).limit(limite)))

    def guardar(self, *registros) -> None:
        self.db.add_all(registros)
        self.db.flush()

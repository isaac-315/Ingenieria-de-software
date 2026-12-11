from sqlalchemy import select

from app.persistence.proveedores.models import ProveedorModel
from app.persistence.proveedores.pedidos import PedidoModel


class PedidoRepositorio:
    def __init__(self, db):
        self.db = db

    def proveedor(self, proveedor_id):
        return self.db.get(ProveedorModel, proveedor_id)

    def buscar(self, pedido_id, bloquear=False):
        consulta = select(PedidoModel).where(PedidoModel.id == pedido_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.db.scalar(consulta)

    def historial(self, proveedor_id, desde, hasta, estado):
        consulta = select(PedidoModel).order_by(PedidoModel.fecha.desc(), PedidoModel.id.desc())
        for valor, filtro in (
            (proveedor_id, lambda v: PedidoModel.proveedor_id == v),
            (desde, lambda v: PedidoModel.fecha >= v),
            (hasta, lambda v: PedidoModel.fecha <= v),
            (estado, lambda v: PedidoModel.estado == v),
        ):
            if valor is not None:
                consulta = consulta.where(filtro(valor))
        return list(self.db.scalars(consulta))

    def guardar(self, pedido):
        self.db.add(pedido)
        self.db.commit()
        return pedido

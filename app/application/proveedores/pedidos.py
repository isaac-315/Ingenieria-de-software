from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from app.domain.proveedores.pedido import ConflictoPedido, EstadoPedido, PedidoNoEncontrado
from app.domain.proveedores.proveedor import ProveedorNoEncontrado
from app.persistence.proveedores.pedidos import DetallePedidoModel, FacturaProveedorModel, PedidoModel


def importe(cantidad, costo):
    return (cantidad * costo).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class PedidoServicio:
    def __init__(self, repositorio):
        self.repo = repositorio

    def consultar(self, pedido_id, bloquear=False):
        pedido = self.repo.buscar(pedido_id, bloquear=bloquear)
        if pedido is None:
            raise PedidoNoEncontrado("Pedido no encontrado")
        return pedido

    def crear(self, proveedor_id, detalles):
        proveedor = self.repo.proveedor(proveedor_id)
        if proveedor is None:
            raise ProveedorNoEncontrado
        if not proveedor.activo:
            raise ConflictoPedido("El proveedor está inactivo")
        if any(detalle["producto"] not in proveedor.productos_suministrados for detalle in detalles):
            raise ConflictoPedido("Cada producto debe figurar entre los suministrados por el proveedor")
        pedido = PedidoModel(
            proveedor_id=proveedor_id, fecha=date.today(), estado=EstadoPedido.BORRADOR,
            detalles=[DetallePedidoModel(**detalle, recibida=0) for detalle in detalles],
        )
        return self.repo.guardar(pedido)

    def cambiar_estado(self, pedido_id, estado):
        pedido = self.consultar(pedido_id, bloquear=True)
        permitidos = {
            EstadoPedido.BORRADOR: {EstadoPedido.ENVIADA, EstadoPedido.ANULADA},
            EstadoPedido.ENVIADA: {EstadoPedido.ANULADA},
        }
        if estado not in permitidos.get(pedido.estado, set()):
            raise ConflictoPedido("Transición de estado no permitida")
        pedido.estado = estado
        return self.repo.guardar(pedido)

    def recepcion(self, pedido_id, cantidades):
        pedido = self.consultar(pedido_id, bloquear=True)
        if pedido.estado not in (EstadoPedido.ENVIADA, EstadoPedido.PARCIAL):
            raise ConflictoPedido("El pedido no admite recepciones en su estado actual")
        detalles = {detalle.id: detalle for detalle in pedido.detalles}
        for detalle_id, cantidad in cantidades.items():
            detalle = detalles.get(detalle_id)
            if detalle is None or detalle.recibida + cantidad > detalle.cantidad:
                raise ConflictoPedido("La línea no existe o la cantidad supera lo pendiente")
        for detalle_id, cantidad in cantidades.items():
            detalles[detalle_id].recibida += cantidad
        pedido.estado = (
            EstadoPedido.RECIBIDA
            if all(d.recibida == d.cantidad for d in pedido.detalles)
            else EstadoPedido.PARCIAL
        )
        return self.repo.guardar(pedido)

    def registrar_factura(self, pedido_id, datos):
        pedido = self.consultar(pedido_id, bloquear=True)
        if pedido.estado not in (EstadoPedido.PARCIAL, EstadoPedido.RECIBIDA):
            raise ConflictoPedido("Se requiere una recepción para asociar la factura")
        if any(factura.numero == datos["numero"] for factura in pedido.facturas):
            raise ConflictoPedido("El número de factura ya está registrado en este pedido")
        pedido.facturas.append(FacturaProveedorModel(**datos, pagada=False))
        return self.repo.guardar(pedido)

    def pagar_factura(self, pedido_id, factura_id):
        pedido = self.consultar(pedido_id, bloquear=True)
        for factura in pedido.facturas:
            if factura.id == factura_id:
                factura.pagada = True
                return self.repo.guardar(pedido)
        raise PedidoNoEncontrado("Factura no encontrada en el pedido")

    def historial(self, proveedor_id, desde, hasta, estado):
        pedidos = self.repo.historial(proveedor_id, desde, hasta, estado)
        return {
            "pedidos": pedidos,
            "total_comprado": sum(
                (importe(d.recibida, d.costo_unitario) for p in pedidos for d in p.detalles),
                Decimal("0.00"),
            ),
            "facturas_pendientes": [
                factura for pedido in pedidos for factura in pedido.facturas if not factura.pagada
            ],
        }

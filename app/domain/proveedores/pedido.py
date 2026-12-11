from enum import StrEnum


class EstadoPedido(StrEnum):
    BORRADOR = "borrador"
    ENVIADA = "enviada"
    PARCIAL = "recibida_parcialmente"
    RECIBIDA = "recibida"
    ANULADA = "anulada"


class PedidoNoEncontrado(Exception):
    pass


class ConflictoPedido(Exception):
    pass

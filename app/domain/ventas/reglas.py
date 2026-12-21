from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum


TASA_IVA = Decimal("0.15")
DOS_DECIMALES = Decimal("0.01")


class EstadoVenta(StrEnum):
    COMPLETADA = "completada"
    ANULADA = "anulada"


class MetodoPago(StrEnum):
    EFECTIVO = "efectivo"
    TARJETA = "tarjeta"
    TRANSFERENCIA = "transferencia"


class ErrorVenta(Exception):
    def __init__(self, mensaje, estado=409):
        super().__init__(mensaje)
        self.estado = estado


def redondear_dinero(valor: Decimal) -> Decimal:
    return valor.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)


def calcular_subtotal_linea(cantidad: Decimal, precio_unitario: Decimal) -> Decimal:
    return redondear_dinero(cantidad * precio_unitario)


def calcular_totales(subtotales: list[Decimal]) -> tuple[Decimal, Decimal, Decimal]:
    subtotal = redondear_dinero(sum(subtotales, Decimal("0.00")))
    iva = redondear_dinero(subtotal * TASA_IVA)
    total = redondear_dinero(subtotal + iva)
    return subtotal, iva, total

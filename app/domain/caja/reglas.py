from collections.abc import Iterable
from decimal import Decimal
from enum import StrEnum


EFECTIVO = "efectivo"
# Billetes y monedas en dólares de circulación en Ecuador.
DENOMINACIONES = frozenset(
    Decimal(valor)
    for valor in ("100", "50", "20", "10", "5", "2", "1", "0.50", "0.25", "0.10", "0.05", "0.01")
)


class EstadoSesion(StrEnum):
    ABIERTA = "abierta"
    EN_ARQUEO = "en_arqueo"
    PENDIENTE = "pendiente_autorizacion"
    CERRADA = "cerrada"


class TipoMovimiento(StrEnum):
    VENTA = "venta"
    ANULACION = "anulacion"
    INGRESO = "ingreso"
    EGRESO = "egreso"


SALIDAS = frozenset({TipoMovimiento.ANULACION, TipoMovimiento.EGRESO})


class ErrorCaja(Exception):
    def __init__(self, mensaje, estado=409):
        super().__init__(mensaje)
        self.estado = estado


def es_efectivo(metodo_pago: str) -> bool:
    return metodo_pago.strip().casefold() == EFECTIVO


def calcular_efectivo_esperado(
    fondo: Decimal, movimientos: Iterable[tuple[str, str, Decimal]]
) -> Decimal:
    """Suma al fondo los movimientos (tipo, método de pago, monto) hechos en efectivo."""
    total = fondo
    for tipo, metodo_pago, monto in movimientos:
        if es_efectivo(metodo_pago):
            total += -monto if tipo in SALIDAS else monto
    return total


def calcular_conteo(conteo: Iterable[tuple[Decimal, int]]) -> Decimal:
    total = Decimal("0.00")
    for denominacion, cantidad in conteo:
        if denominacion not in DENOMINACIONES:
            raise ErrorCaja(f"Denominación no válida: {denominacion}", 422)
        total += denominacion * cantidad
    return total


def requiere_autorizacion(diferencia: Decimal, umbral: Decimal) -> bool:
    return abs(diferencia) > umbral

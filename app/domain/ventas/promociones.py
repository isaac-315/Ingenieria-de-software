from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.domain.ventas.reglas import redondear_dinero


class TipoPromocion(StrEnum):
    PORCENTAJE = "porcentaje"
    MONTO_FIJO = "monto_fijo"


def esta_vigente(activa: bool, inicio: date, fin: date, dia: date) -> bool:
    return activa and inicio <= dia <= fin


def calcular_descuento(
    tipo: str, valor: Decimal, cantidad: Decimal, precio_unitario: Decimal
) -> Decimal:
    """El monto fijo se aplica por unidad. El descuento nunca supera el importe de la línea."""
    bruto = redondear_dinero(cantidad * precio_unitario)
    if tipo == TipoPromocion.PORCENTAJE:
        descuento = bruto * valor / 100
    else:
        descuento = cantidad * valor
    return min(redondear_dinero(descuento), bruto)

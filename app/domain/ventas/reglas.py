from collections.abc import Iterable
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum


DOS_DECIMALES = Decimal("0.01")
MAXIMO_EN_ESPERA = 5


class EstadoVenta(StrEnum):
    EN_ESPERA = "en_espera"
    COMPLETADA = "completada"
    CANCELADA = "cancelada"
    ANULADA = "anulada"


class MetodoPago(StrEnum):
    EFECTIVO = "efectivo"
    TARJETA = "tarjeta"
    TRANSFERENCIA = "transferencia"
    MIXTO = "mixto"


class ErrorVenta(Exception):
    def __init__(self, mensaje, estado=409):
        super().__init__(mensaje)
        self.estado = estado


def redondear_dinero(valor: Decimal) -> Decimal:
    return valor.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)


def calcular_subtotal_linea(cantidad: Decimal, precio_unitario: Decimal) -> Decimal:
    return redondear_dinero(cantidad * precio_unitario)


def calcular_iva(base: Decimal, tarifa: Decimal) -> Decimal:
    return redondear_dinero(base * tarifa / 100)


def agrupar_iva(
    lineas: Iterable[tuple[Decimal, Decimal]],
) -> dict[Decimal, tuple[Decimal, Decimal]]:
    """Agrupa líneas (subtotal, tarifa) y devuelve la base y el IVA de cada tarifa."""
    bases: dict[Decimal, Decimal] = {}
    for subtotal, tarifa in lineas:
        bases[tarifa] = bases.get(tarifa, Decimal("0.00")) + subtotal
    return {tarifa: (base, calcular_iva(base, tarifa)) for tarifa, base in bases.items()}


def calcular_totales(
    lineas: Iterable[tuple[Decimal, Decimal]],
) -> tuple[Decimal, Decimal, Decimal]:
    grupos = agrupar_iva(lineas).values()
    subtotal = redondear_dinero(sum((base for base, _ in grupos), Decimal("0.00")))
    iva = redondear_dinero(sum((iva for _, iva in grupos), Decimal("0.00")))
    return subtotal, iva, subtotal + iva


def validar_suma_pagos(valores: list[Decimal], total: Decimal) -> None:
    suma = sum(valores, Decimal("0.00"))
    if suma != total:
        raise ErrorVenta(f"Los pagos suman {suma} y el total es {total}", 422)


def calcular_vuelto(valor: Decimal, recibido: Decimal | None) -> Decimal:
    if recibido is None:
        return Decimal("0.00")
    if recibido < valor:
        raise ErrorVenta("El efectivo recibido no cubre el pago", 422)
    return recibido - valor

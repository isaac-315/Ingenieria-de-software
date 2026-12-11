from decimal import Decimal, ROUND_HALF_UP


class ErrorInventario(Exception):
    def __init__(self, mensaje, estado=409):
        super().__init__(mensaje)
        self.estado = estado


def nuevo_stock(stock, cantidad, permitir_negativo=False):
    resultado = stock + cantidad
    if resultado < 0 and not permitir_negativo:
        raise ErrorInventario(f"Stock insuficiente: disponible {stock}")
    return resultado


def costo_promedio(stock, costo_actual, cantidad, costo_recibido):
    stock = max(stock, Decimal(0))
    promedio = (stock * costo_actual + cantidad * costo_recibido) / (stock + cantidad)
    return promedio.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

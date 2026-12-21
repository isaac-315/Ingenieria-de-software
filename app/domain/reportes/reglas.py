from datetime import date


MAXIMO_DIAS = 366


class ErrorReporte(Exception):
    def __init__(self, mensaje, estado=422):
        super().__init__(mensaje)
        self.estado = estado


def validar_periodo(desde: date, hasta: date) -> None:
    if desde > hasta:
        raise ErrorReporte("La fecha inicial no puede ser posterior a la final")
    if (hasta - desde).days >= MAXIMO_DIAS:
        raise ErrorReporte(f"El período no puede superar {MAXIMO_DIAS} días")

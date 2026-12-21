from enum import StrEnum
from re import fullmatch


class TipoDocumento(StrEnum):
    CEDULA = "cedula"
    RUC = "ruc"
    PASAPORTE = "pasaporte"


FORMATOS = {
    TipoDocumento.CEDULA: r"[0-9]{10}",
    TipoDocumento.RUC: r"[0-9]{13}",
    TipoDocumento.PASAPORTE: r"[A-Z0-9]{5,20}",
}


def deducir_tipo(identificacion: str) -> TipoDocumento | None:
    """Un número de 10 o 13 dígitos se reconoce solo; el pasaporte debe indicarse."""
    for tipo in (TipoDocumento.CEDULA, TipoDocumento.RUC):
        if fullmatch(FORMATOS[tipo], identificacion):
            return tipo
    return None


def documento_valido(tipo: TipoDocumento, identificacion: str) -> bool:
    return fullmatch(FORMATOS[tipo], identificacion) is not None

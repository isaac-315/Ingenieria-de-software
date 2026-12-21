from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


INTERVALO_REINTENTO = timedelta(minutes=5)
PLAZO_ALERTA = timedelta(hours=24)


class TipoComprobante(StrEnum):
    FACTURA = "factura"
    NOTA_CREDITO = "nota_credito"


CODIGO_SRI = {TipoComprobante.FACTURA: "01", TipoComprobante.NOTA_CREDITO: "04"}


class EstadoComprobante(StrEnum):
    PENDIENTE = "pendiente"
    AUTORIZADO = "autorizado"
    NO_AUTORIZADO = "no_autorizado"


class SriNoDisponible(Exception):
    """El SRI no respondió: el comprobante sigue pendiente y se reintenta."""


@dataclass(frozen=True)
class RespuestaSri:
    autorizado: bool
    mensaje: str
    numero_autorizacion: str | None = None


@dataclass(frozen=True)
class Emisor:
    ruc: str
    razon_social: str
    direccion: str
    establecimiento: str
    punto_emision: str
    ambiente: str


@dataclass(frozen=True)
class Comprador:
    tipo_identificacion: str
    identificacion: str
    nombre: str


CONSUMIDOR_FINAL = Comprador("07", "9999999999999", "CONSUMIDOR FINAL")
TIPO_IDENTIFICACION_SRI = {"ruc": "04", "cedula": "05", "pasaporte": "06"}


def digito_modulo_11(numero: str) -> str:
    suma = sum(int(digito) * (2 + i % 6) for i, digito in enumerate(reversed(numero)))
    resultado = 11 - suma % 11
    return {11: "0", 10: "1"}.get(resultado, str(resultado))


def generar_clave_acceso(
    fecha: date, tipo: TipoComprobante, emisor: Emisor, secuencial: int, codigo: str
) -> str:
    """Clave de 49 dígitos según la ficha técnica del SRI (emisión normal)."""
    base = (
        f"{fecha:%d%m%Y}{CODIGO_SRI[tipo]}{emisor.ruc}{emisor.ambiente}"
        f"{emisor.establecimiento}{emisor.punto_emision}{secuencial:09d}{codigo}1"
    )
    return base + digito_modulo_11(base)

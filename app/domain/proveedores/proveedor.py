from dataclasses import dataclass
from enum import IntEnum


class CondicionPago(IntEnum):
    CONTADO = 0
    OCHO_DIAS = 8
    QUINCE_DIAS = 15
    TREINTA_DIAS = 30


@dataclass
class DatosProveedor:
    razon_social: str
    ruc: str
    persona_contacto: str
    telefono: str
    correo: str
    direccion: str
    condicion_pago: CondicionPago
    dias_entrega: int
    productos_suministrados: list[str]


@dataclass
class Proveedor(DatosProveedor):
    id: int
    activo: bool


class RucDuplicado(Exception):
    pass


class ProveedorNoEncontrado(Exception):
    pass

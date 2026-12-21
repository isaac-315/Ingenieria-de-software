from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from re import fullmatch

from app.domain.configuracion.reglas import ErrorConfiguracion


# Tarifas de IVA con código en el catálogo del SRI.
TARIFAS_IVA = frozenset(Decimal(tarifa) for tarifa in ("0", "5", "8", "12", "14", "15"))


def _tarifa(valor: str) -> bool:
    return Decimal(valor) in TARIFAS_IVA


def _dinero(valor: str) -> bool:
    return fullmatch(r"\d{1,6}(\.\d{1,2})?", valor) is not None


def _patron(expresion: str) -> Callable[[str], bool]:
    return lambda valor: fullmatch(expresion, valor) is not None


@dataclass(frozen=True)
class Definicion:
    inicial: str
    descripcion: str
    es_valido: Callable[[str], bool]


PARAMETROS = {
    "iva_general": Definicion("15", "Tarifa de IVA de los productos nuevos (%)", _tarifa),
    "caja_umbral_diferencia": Definicion(
        "1.00", "Diferencia máxima para cerrar la caja sin autorización ($)", _dinero
    ),
    "negocio_ruc": Definicion("9999999999001", "RUC del emisor", _patron(r"\d{10}001")),
    "negocio_razon_social": Definicion(
        "MINIMERCADO SIN CONFIGURAR", "Razón social del emisor", _patron(r".{1,300}")
    ),
    "negocio_direccion": Definicion(
        "DIRECCION SIN CONFIGURAR", "Dirección matriz del emisor", _patron(r".{1,300}")
    ),
    "sri_establecimiento": Definicion("001", "Código de establecimiento", _patron(r"\d{3}")),
    "sri_punto_emision": Definicion("001", "Código del punto de emisión", _patron(r"\d{3}")),
    "sri_ambiente": Definicion("1", "Ambiente del SRI: 1 pruebas, 2 producción", _patron("[12]")),
    "sri_version_factura": Definicion("1.1.0", "Versión del esquema de factura", _patron(r"\d\.\d\.\d")),
    "sri_version_nota_credito": Definicion(
        "1.1.0", "Versión del esquema de nota de crédito", _patron(r"\d\.\d\.\d")
    ),
}


def definicion(clave: str) -> Definicion:
    if clave not in PARAMETROS:
        raise ErrorConfiguracion("Parámetro no encontrado", 404)
    return PARAMETROS[clave]


def validar_parametro(clave: str, valor: str) -> str:
    valor = valor.strip()
    try:
        valido = definicion(clave).es_valido(valor)
    except InvalidOperation:
        valido = False
    if not valido:
        raise ErrorConfiguracion(f"Valor no válido para {clave}", 422)
    return valor

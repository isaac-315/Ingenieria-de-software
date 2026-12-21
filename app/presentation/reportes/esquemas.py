from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.domain.caja.reglas import EstadoSesion


class Fila(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class VentasPorMetodo(Fila):
    metodo_pago: str
    pagos: int
    total: Decimal


class ClienteReporte(Fila):
    cliente_id: int
    nombres: str
    compras: int
    total: Decimal


class ResumenVentas(BaseModel):
    desde: date
    hasta: date
    cantidad: int
    anuladas: int
    subtotal: Decimal
    descuento: Decimal
    iva: Decimal
    total: Decimal
    ticket_promedio: Decimal
    por_metodo_pago: list[VentasPorMetodo]


class ProductoVendido(Fila):
    producto_id: int
    codigo: str
    descripcion: str
    cantidad: Decimal
    importe: Decimal


class ProductoValorizado(BaseModel):
    producto_id: int
    codigo: str
    descripcion: str
    stock: Decimal
    costo: Decimal
    valor: Decimal
    bajo_minimo: bool


class InventarioValorizado(BaseModel):
    valor_total: Decimal
    productos_bajo_minimo: int
    productos: list[ProductoValorizado]


class CierreReporte(Fila):
    id: int
    sesion_id: int
    usuario_id: int
    estado: EstadoSesion
    fecha: datetime
    efectivo_esperado: Decimal
    efectivo_contado: Decimal
    diferencia: Decimal

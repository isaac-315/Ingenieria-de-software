from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from app.domain.ventas.reglas import EstadoVenta, MetodoPago


Cantidad = Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=3)]


class DetalleVentaEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    producto_id: PositiveInt
    cantidad: Cantidad


class VentaEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    numero_comprobante: str | None = Field(default=None, min_length=1, max_length=40)
    cliente_id: PositiveInt | None = None
    metodo_pago: MetodoPago = MetodoPago.EFECTIVO
    detalles: list[DetalleVentaEntrada] = Field(min_length=1, max_length=200)


class DetalleVentaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    producto_id: int
    cantidad: Decimal
    precio_unitario: Decimal
    subtotal: Decimal


class VentaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    numero_comprobante: str
    cliente_id: int | None
    usuario_id: int
    sesion_caja_id: int | None
    fecha: datetime
    subtotal: Decimal
    iva: Decimal
    total: Decimal
    metodo_pago: str
    estado: EstadoVenta
    detalles: list[DetalleVentaSalida]

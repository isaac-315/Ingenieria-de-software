from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints

from app.domain.proveedores.pedido import EstadoPedido


TextoProducto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Cantidad = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]
Costo = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class DetalleEntrada(BaseModel):
    producto: TextoProducto
    cantidad: Cantidad
    costo_unitario: Costo


class PedidoEntrada(BaseModel):
    proveedor_id: PositiveInt
    detalles: list[DetalleEntrada] = Field(min_length=1, max_length=200)


class CambioPedido(BaseModel):
    estado: Literal[EstadoPedido.ENVIADA, EstadoPedido.ANULADA]


class RecepcionEntrada(BaseModel):
    cantidades: dict[PositiveInt, Cantidad] = Field(min_length=1, max_length=200)


class FacturaEntrada(BaseModel):
    numero: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    valor: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    vencimiento: date


class FacturaSalida(FacturaEntrada):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pedido_id: int
    pagada: bool


class DetalleSalida(DetalleEntrada):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recibida: Decimal


class PedidoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    proveedor_id: int
    fecha: date
    estado: EstadoPedido
    detalles: list[DetalleSalida]
    facturas: list[FacturaSalida]


class HistorialSalida(BaseModel):
    pedidos: list[PedidoSalida]
    total_comprado: Decimal
    facturas_pendientes: list[FacturaSalida]

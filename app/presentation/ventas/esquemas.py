from datetime import datetime
from decimal import Decimal
from re import search
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

from app.domain.ventas.facturacion import EstadoComprobante
from app.domain.ventas.reglas import EstadoVenta


Cantidad = Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=3)]
Dinero = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Metodo = Literal["efectivo", "tarjeta", "transferencia"]


class DetalleVentaEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    producto_id: PositiveInt
    cantidad: Cantidad


class PagoEntrada(BaseModel):
    """De la tarjeta solo se aceptan los últimos cuatro dígitos."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    metodo: Metodo
    valor: Dinero
    recibido: Dinero | None = Field(default=None, description="Efectivo entregado por el cliente")
    ultimos_digitos: str | None = Field(default=None, pattern=r"^[0-9]{4}$")
    referencia: str | None = Field(default=None, max_length=100)
    numero_aprobacion: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{1,12}$")

    @model_validator(mode="after")
    def validar_metodo(self):
        if self.recibido is not None and self.metodo != "efectivo":
            raise ValueError("El valor recibido solo se usa con efectivo")
        if self.metodo != "tarjeta" and (self.ultimos_digitos or self.numero_aprobacion):
            raise ValueError("Los datos de tarjeta solo se usan con tarjeta")
        if self.metodo == "tarjeta" and search(r"(\d[ -]?){12,}", self.referencia or ""):
            raise ValueError("No registre el número completo de la tarjeta")
        return self


class Cobro(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    metodo_pago: Metodo = Field(default="efectivo", description="Se usa si no se envían pagos")
    pagos: list[PagoEntrada] | None = Field(
        default=None, min_length=1, max_length=10, description="Su suma debe ser igual al total"
    )


class SuspensionEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    numero_comprobante: str | None = Field(default=None, min_length=1, max_length=40)
    cliente_id: PositiveInt | None = None
    detalles: list[DetalleVentaEntrada] = Field(min_length=1, max_length=200)


class VentaEntrada(Cobro, SuspensionEntrada):
    pass


class CobroEnEspera(Cobro):
    detalles: list[DetalleVentaEntrada] | None = Field(
        default=None, min_length=1, max_length=200,
        description="Reemplaza las líneas de la venta al reanudarla",
    )


class AnulacionEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    motivo: str = Field(default="Anulación de la venta", min_length=1, max_length=300)


class DetalleVentaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    producto_id: int
    cantidad: Decimal
    precio_unitario: Decimal
    descuento: Decimal
    tarifa_iva: Decimal
    subtotal: Decimal


class PagoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    metodo: str
    valor: Decimal
    vuelto: Decimal
    ultimos_digitos: str | None
    referencia: str | None
    numero_aprobacion: str | None


class FacturaResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    numeracion: str
    clave_acceso: str
    estado: EstadoComprobante


class VentaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    numero_comprobante: str
    cliente_id: int | None
    usuario_id: int
    sesion_caja_id: int | None
    fecha: datetime
    subtotal: Decimal
    descuento: Decimal
    iva: Decimal
    total: Decimal
    metodo_pago: str
    estado: EstadoVenta
    detalles: list[DetalleVentaSalida]
    pagos: list[PagoSalida]
    factura: FacturaResumen | None

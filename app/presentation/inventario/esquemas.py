from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, PositiveInt, StringConstraints, model_validator


Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Cantidad = Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=3)]
Dinero = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]


class ProductoEntrada(BaseModel):
    codigo: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")
    descripcion: Texto
    unidad: str = Field(min_length=1, max_length=30)
    codigo_barras: str | None = Field(default=None, pattern=r"^[!-~]{1,64}$")
    formato: Literal["Code128", "EAN13"] = "Code128"
    perecible: bool = False
    precio: Dinero
    minimo: Decimal = Field(ge=0, max_digits=15, decimal_places=3)

    @model_validator(mode="after")
    def validar_barras(self):
        if self.formato == "EAN13":
            codigo = self.codigo_barras
            if not codigo or len(codigo) != 13 or not codigo.isascii() or not codigo.isdigit():
                raise ValueError("EAN13 requiere 13 dígitos")
            if sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(codigo)) % 10:
                raise ValueError("Dígito de control EAN13 inválido")
        return self


class AjusteEntrada(BaseModel):
    cantidad: Decimal = Field(max_digits=15, decimal_places=3)
    motivo: Texto
    documento: Texto


class PrecioEntrada(BaseModel):
    precio: Dinero


class LineaRecepcion(BaseModel):
    producto_id: PositiveInt
    detalle_pedido_id: PositiveInt | None = None
    cantidad: Cantidad
    costo_unitario: Dinero
    lote: str = Field(min_length=1, max_length=60)
    caducidad: date | None = None
    ubicacion: Texto


class RecepcionEntrada(BaseModel):
    referencia: Texto
    proveedor_id: PositiveInt
    pedido_id: PositiveInt | None = None
    factura: str = Field(min_length=1, max_length=60)
    lineas: list[LineaRecepcion] = Field(min_length=1, max_length=200)

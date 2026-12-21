from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.caja.reglas import EstadoSesion, TipoMovimiento


class AperturaEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fondo_inicial: Decimal = Field(ge=0, max_digits=12, decimal_places=2, examples=["50.00"])


class MovimientoEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    tipo: Literal["ingreso", "egreso"]
    monto: Decimal = Field(gt=0, max_digits=12, decimal_places=2, examples=["10.00"])
    motivo: str = Field(min_length=1, max_length=250)


class LineaConteo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    denominacion: Decimal = Field(gt=0, max_digits=5, decimal_places=2, examples=["20.00"])
    cantidad: Annotated[int, Field(ge=0, le=100_000)]


class CierreEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    conteo: list[LineaConteo] = Field(max_length=50)
    observacion: str | None = Field(default=None, max_length=250)


class SesionSalida(BaseModel):
    """No incluye el efectivo esperado: el conteo del cajero debe ser a ciegas."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario_id: int
    fondo_inicial: Decimal
    estado: EstadoSesion
    apertura: datetime


class MovimientoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sesion_id: int
    venta_id: int | None
    usuario_id: int
    tipo: TipoMovimiento
    metodo_pago: str
    monto: Decimal
    motivo: str
    fecha: datetime


class CierreSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sesion: SesionSalida
    efectivo_esperado: Decimal
    efectivo_contado: Decimal
    diferencia: Decimal
    conteo: list[LineaConteo]
    observacion: str | None
    fecha: datetime
    autorizador_id: int | None
    autorizacion: datetime | None

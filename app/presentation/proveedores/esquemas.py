from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.domain.proveedores.proveedor import CondicionPago


class ProveedorEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    razon_social: str = Field(min_length=1, max_length=150)
    ruc: str = Field(pattern=r"^[0-9]{13}$", examples=["0000000000001"])
    persona_contacto: str = Field(min_length=1, max_length=100)
    telefono: str = Field(min_length=1, max_length=30)
    correo: EmailStr = Field(max_length=150)
    direccion: str = Field(min_length=1, max_length=250)
    condicion_pago: CondicionPago = Field(description="0 (contado), 8, 15 o 30 días.")
    dias_entrega: int = Field(ge=0, le=2_147_483_647)
    productos_suministrados: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    ] = Field(default_factory=list)


class ProveedorSalida(ProveedorEntrada):
    model_config = ConfigDict(from_attributes=True)

    id: int
    activo: bool


class EstadoProveedor(BaseModel):
    activo: bool

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.domain.clientes.documento import TipoDocumento, deducir_tipo, documento_valido


class ClienteEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    tipo_documento: TipoDocumento | None = Field(
        default=None, description="Obligatorio para pasaporte; cédula y RUC se deducen del número"
    )
    identificacion: str = Field(
        min_length=5, max_length=20, examples=["0102030405", "0102030405001"]
    )
    nombres: str = Field(min_length=1, max_length=150)
    correo: EmailStr = Field(max_length=150)
    telefono: str = Field(min_length=1, max_length=30)
    direccion: str = Field(min_length=1, max_length=250)
    fecha_nacimiento: date | None = None
    consentimiento: Literal[True] = Field(
        description="El cliente autoriza el tratamiento de sus datos personales"
    )

    @field_validator("fecha_nacimiento")
    @classmethod
    def validar_nacimiento(cls, valor):
        if valor is not None and valor > date.today():
            raise ValueError("La fecha de nacimiento no puede ser futura")
        return valor

    @model_validator(mode="after")
    def validar_documento(self):
        self.identificacion = self.identificacion.upper()
        self.tipo_documento = self.tipo_documento or deducir_tipo(self.identificacion)
        if self.tipo_documento is None or not documento_valido(
            self.tipo_documento, self.identificacion
        ):
            raise ValueError("La identificación no corresponde al tipo de documento")
        return self

    def valores(self) -> dict:
        datos = self.model_dump(exclude={"consentimiento"})
        if self.fecha_nacimiento is not None:
            datos["fecha_nacimiento"] = self.fecha_nacimiento.isoformat()
        return datos


class ClienteSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo_documento: TipoDocumento
    identificacion: str
    nombres: str
    correo: str
    telefono: str
    direccion: str
    fecha_nacimiento: date | None
    fecha_consentimiento: datetime | None
    activo: bool
    anonimizado: bool


class EstadoCliente(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activo: bool

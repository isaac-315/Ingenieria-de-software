from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ClienteEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    identificacion: str = Field(
        pattern=r"^([0-9]{10}|[0-9]{13})$",
        examples=["0102030405", "0102030405001"],
    )
    nombres: str = Field(min_length=1, max_length=150)
    correo: EmailStr = Field(max_length=150)
    telefono: str = Field(min_length=1, max_length=30)
    direccion: str = Field(min_length=1, max_length=250)


class ClienteSalida(ClienteEntrada):
    model_config = ConfigDict(from_attributes=True)

    id: int
    activo: bool


class EstadoCliente(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activo: bool

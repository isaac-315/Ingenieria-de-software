from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, PositiveInt, SecretStr


Clave = Annotated[SecretStr, Field(min_length=8, max_length=128)]


class UsuarioEdicion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    nombre: str = Field(min_length=1, max_length=100)
    correo: EmailStr = Field(max_length=150)
    perfil_id: PositiveInt


class UsuarioEntrada(UsuarioEdicion):
    clave: Clave

    def valores(self) -> dict:
        return {**self.model_dump(exclude={"clave"}), "clave": self.clave.get_secret_value()}


class ClaveEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clave: Clave


class EstadoUsuario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activo: bool


class PerfilSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    descripcion: str
    activo: bool


class UsuarioSalida(BaseModel):
    """No expone el hash de la clave."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    correo: str
    activo: bool
    perfil: PerfilSalida

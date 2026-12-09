
from dataclasses import dataclass


@dataclass
class Usuario:
    id: int | None
    nombre: str
    correo: str
    password_hash: str
    perfil_id: int
    activo: bool = True

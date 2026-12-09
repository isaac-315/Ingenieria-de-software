
from dataclasses import dataclass


@dataclass
class Perfil:
    id: int | None
    nombre: str
    descripcion: str
    activo: bool = True

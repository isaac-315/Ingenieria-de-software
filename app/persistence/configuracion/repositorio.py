from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.persistence.configuracion.models import (
    BitacoraModel, ParametroModel, PerfilModel, UsuarioModel,
)


class ConfiguracionRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def listar_perfiles(self) -> list[PerfilModel]:
        return list(self.db.scalars(select(PerfilModel).order_by(PerfilModel.id)))

    def buscar_perfil(self, perfil_id: int) -> PerfilModel | None:
        return self.db.get(PerfilModel, perfil_id)

    def buscar_perfil_por_nombre(self, nombre: str) -> PerfilModel | None:
        consulta = select(PerfilModel).where(func.lower(PerfilModel.nombre) == nombre.lower())
        return self.db.scalars(consulta).first()

    def buscar_usuario(self, usuario_id: int, bloquear: bool = False) -> UsuarioModel | None:
        consulta = select(UsuarioModel).where(UsuarioModel.id == usuario_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.db.scalar(consulta)

    def buscar_usuario_por_correo(self, correo: str) -> UsuarioModel | None:
        consulta = select(UsuarioModel).where(func.lower(UsuarioModel.correo) == correo.lower())
        return self.db.scalars(consulta).first()

    def listar_usuarios(
        self, activo: bool | None = None, limite: int = 50, desplazamiento: int = 0
    ) -> list[UsuarioModel]:
        consulta = select(UsuarioModel).order_by(UsuarioModel.id)
        if activo is not None:
            consulta = consulta.where(UsuarioModel.activo == activo)
        return list(self.db.scalars(consulta.offset(desplazamiento).limit(limite)))

    def buscar_parametro(self, clave: str) -> ParametroModel | None:
        return self.db.get(ParametroModel, clave)

    def bitacora(
        self, evento: str | None, usuario_id: int | None, limite: int, desplazamiento: int
    ) -> list[BitacoraModel]:
        consulta = select(BitacoraModel).order_by(BitacoraModel.id.desc())
        if evento is not None:
            consulta = consulta.where(BitacoraModel.evento == evento)
        if usuario_id is not None:
            consulta = consulta.where(BitacoraModel.usuario_id == usuario_id)
        return list(self.db.scalars(consulta.offset(desplazamiento).limit(limite)))

    def guardar(self, *registros) -> None:
        self.db.add_all(registros)
        self.db.flush()

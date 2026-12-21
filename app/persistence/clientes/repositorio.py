from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.cifrado import huella
from app.persistence.clientes.models import ClienteModel


class ClienteRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def buscar(self, cliente_id: int, bloquear: bool = False) -> ClienteModel | None:
        consulta = select(ClienteModel).where(ClienteModel.id == cliente_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.db.scalar(consulta)

    def buscar_por_identificacion(self, identificacion: str, tipo: str) -> ClienteModel | None:
        consulta = select(ClienteModel).where(
            ClienteModel.documento_huella == huella(identificacion),
            ClienteModel.tipo_documento == tipo,
        )
        return self.db.scalar(consulta)

    def listar(
        self,
        activo: bool | None = None,
        limite: int = 50,
        desplazamiento: int = 0,
        identificacion: str | None = None,
    ) -> list[ClienteModel]:
        consulta = select(ClienteModel).order_by(ClienteModel.id)
        if activo is not None:
            consulta = consulta.where(ClienteModel.activo == activo)
        if identificacion is not None:
            consulta = consulta.where(
                ClienteModel.documento_huella == huella(identificacion.strip().upper())
            )
        return list(self.db.scalars(consulta.offset(desplazamiento).limit(limite)))

    def guardar(self, *registros: ClienteModel) -> None:
        self.db.add_all(registros)
        self.db.flush()

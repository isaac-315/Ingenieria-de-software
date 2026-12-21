from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.caja.reglas import EstadoSesion
from app.domain.ventas.reglas import EstadoVenta
from app.persistence.caja.models import MovimientoCajaModel, SesionCajaModel
from app.persistence.ventas.models import VentaModel


class CajaRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def _una(self, consulta, bloquear: bool) -> SesionCajaModel | None:
        if bloquear:
            # Relee la fila: otra transacción pudo cambiarla mientras se esperaba el bloqueo.
            consulta = consulta.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(consulta)

    def buscar(self, sesion_id: int, bloquear: bool = False) -> SesionCajaModel | None:
        return self._una(select(SesionCajaModel).where(SesionCajaModel.id == sesion_id), bloquear)

    def en_uso(self, usuario_id: int, bloquear: bool = False) -> SesionCajaModel | None:
        consulta = select(SesionCajaModel).where(
            SesionCajaModel.usuario_id == usuario_id,
            SesionCajaModel.estado.in_((EstadoSesion.ABIERTA, EstadoSesion.EN_ARQUEO)),
        )
        return self._una(consulta, bloquear)

    def listar(
        self,
        usuario_id: int | None = None,
        estado: str | None = None,
        limite: int = 50,
        desplazamiento: int = 0,
    ) -> list[SesionCajaModel]:
        consulta = select(SesionCajaModel).order_by(SesionCajaModel.id.desc())
        if usuario_id is not None:
            consulta = consulta.where(SesionCajaModel.usuario_id == usuario_id)
        if estado is not None:
            consulta = consulta.where(SesionCajaModel.estado == estado)
        return list(self.db.scalars(consulta.offset(desplazamiento).limit(limite)))

    def movimientos(self, sesion_id: int) -> list[MovimientoCajaModel]:
        consulta = select(MovimientoCajaModel).where(MovimientoCajaModel.sesion_id == sesion_id)
        return list(self.db.scalars(consulta.order_by(MovimientoCajaModel.id)))

    def ventas_en_espera(self, sesion_id: int) -> int:
        return self.db.scalar(
            select(func.count()).select_from(VentaModel).where(
                VentaModel.sesion_caja_id == sesion_id, VentaModel.estado == EstadoVenta.EN_ESPERA
            )
        )

    def guardar(self, *registros) -> None:
        self.db.add_all(registros)
        self.db.flush()

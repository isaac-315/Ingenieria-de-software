from datetime import UTC, datetime
from decimal import Decimal

from app.application.configuracion.bitacora import registrar_evento
from app.domain.configuracion.parametros import PARAMETROS, definicion, validar_parametro
from app.persistence.configuracion.models import ParametroModel
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio


class ParametroServicio:
    def __init__(self, repositorio: ConfiguracionRepositorio):
        self.repo = repositorio

    def valor(self, clave: str) -> str:
        inicial = definicion(clave).inicial
        parametro = self.repo.buscar_parametro(clave)
        return parametro.valor if parametro else inicial

    def decimal(self, clave: str) -> Decimal:
        return Decimal(self.valor(clave))

    def _detalle(self, clave: str) -> dict:
        return {
            "clave": clave, "valor": self.valor(clave), "descripcion": PARAMETROS[clave].descripcion,
        }

    def listar(self) -> list[dict]:
        return [self._detalle(clave) for clave in PARAMETROS]

    def actualizar(self, clave: str, valor: str, usuario_id: int) -> dict:
        nuevo = validar_parametro(clave, valor)
        anterior = self.valor(clave)
        parametro = self.repo.buscar_parametro(clave) or ParametroModel(clave=clave)
        parametro.valor = nuevo
        parametro.usuario_id = usuario_id
        parametro.actualizado = datetime.now(UTC)
        self.repo.guardar(parametro)
        registrar_evento(
            self.repo.db, usuario_id, "parametro_actualizado", "parametro", clave, anterior, nuevo
        )
        return self._detalle(clave)

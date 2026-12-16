from app.domain.clientes.reglas import ErrorCliente
from app.persistence.clientes.models import ClienteModel
from app.persistence.clientes.repositorio import ClienteRepositorio


class ClienteServicio:
    def __init__(self, repositorio: ClienteRepositorio):
        self.repo = repositorio
        self.db = repositorio.db

    def _buscar(self, cliente_id: int, bloquear: bool = False) -> ClienteModel:
        cliente = self.repo.buscar(cliente_id, bloquear=bloquear)
        if cliente is None:
            raise ErrorCliente("Cliente no encontrado", 404)
        return cliente

    def registrar(self, datos: dict) -> ClienteModel:
        if self.repo.buscar_por_identificacion(datos["identificacion"]) is not None:
            raise ErrorCliente("Identificación ya registrada", 409)
        cliente = ClienteModel(**datos, activo=True)
        self.repo.guardar(cliente)
        return cliente

    def listar(
        self,
        activo: bool | None = None,
        limite: int = 50,
        desplazamiento: int = 0,
        identificacion: str | None = None,
    ) -> list[ClienteModel]:
        return self.repo.listar(
            activo=activo,
            limite=limite,
            desplazamiento=desplazamiento,
            identificacion=identificacion,
        )

    def consultar(self, cliente_id: int) -> ClienteModel:
        return self._buscar(cliente_id)

    def consultar_por_identificacion(self, identificacion: str) -> ClienteModel:
        cliente = self.repo.buscar_por_identificacion(identificacion)
        if cliente is None:
            raise ErrorCliente("Cliente no encontrado", 404)
        return cliente

    def editar(self, cliente_id: int, datos: dict) -> ClienteModel:
        cliente = self._buscar(cliente_id, bloquear=True)
        if datos["identificacion"] != cliente.identificacion:
            existente = self.repo.buscar_por_identificacion(datos["identificacion"])
            if existente is not None and existente.id != cliente.id:
                raise ErrorCliente("Identificación ya registrada", 409)
        for atributo, valor in datos.items():
            setattr(cliente, atributo, valor)
        self.repo.guardar(cliente)
        return cliente

    def cambiar_estado(self, cliente_id: int, activo: bool) -> ClienteModel:
        cliente = self._buscar(cliente_id, bloquear=True)
        cliente.activo = activo
        self.repo.guardar(cliente)
        return cliente

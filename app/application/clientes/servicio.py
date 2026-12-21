from datetime import UTC, datetime

from app.application.configuracion.bitacora import registrar_evento
from app.domain.clientes.reglas import ErrorCliente
from app.persistence.clientes.models import ClienteModel
from app.persistence.clientes.repositorio import ClienteRepositorio


ANONIMO = "ANONIMIZADO"


class ClienteServicio:
    def __init__(self, repositorio: ClienteRepositorio):
        self.repo = repositorio
        self.db = repositorio.db

    def _buscar(self, cliente_id: int, bloquear: bool = False) -> ClienteModel:
        cliente = self.repo.buscar(cliente_id, bloquear=bloquear)
        if cliente is None:
            raise ErrorCliente("Cliente no encontrado", 404)
        return cliente

    def _editable(self, cliente_id: int) -> ClienteModel:
        cliente = self._buscar(cliente_id, bloquear=True)
        if cliente.anonimizado:
            raise ErrorCliente("El cliente fue anonimizado")
        return cliente

    def _validar_documento(self, datos: dict, cliente_id: int | None = None) -> None:
        existente = self.repo.buscar_por_identificacion(
            datos["identificacion"], datos["tipo_documento"]
        )
        if existente is not None and existente.id != cliente_id:
            raise ErrorCliente("Identificación ya registrada", 409)

    def _consentir(self, cliente: ClienteModel, usuario_id: int) -> None:
        cliente.fecha_consentimiento = datetime.now(UTC)
        cliente.usuario_consentimiento_id = usuario_id

    def _auditar(self, usuario_id: int, evento: str, cliente_id: int | None = None) -> None:
        registrar_evento(self.db, usuario_id, evento, "cliente", cliente_id)

    def registrar(self, datos: dict, usuario_id: int) -> ClienteModel:
        self._validar_documento(datos)
        cliente = ClienteModel(**datos, activo=True, anonimizado=False)
        self._consentir(cliente, usuario_id)
        self.repo.guardar(cliente)
        self._auditar(usuario_id, "cliente_registrado", cliente.id)
        return cliente

    def listar(
        self,
        usuario_id: int,
        activo: bool | None = None,
        limite: int = 50,
        desplazamiento: int = 0,
        identificacion: str | None = None,
    ) -> list[ClienteModel]:
        self._auditar(usuario_id, "clientes_consultados")
        return self.repo.listar(
            activo=activo,
            limite=limite,
            desplazamiento=desplazamiento,
            identificacion=identificacion,
        )

    def consultar(self, cliente_id: int, usuario_id: int) -> ClienteModel:
        cliente = self._buscar(cliente_id)
        self._auditar(usuario_id, "cliente_consultado", cliente_id)
        return cliente

    def editar(self, cliente_id: int, datos: dict, usuario_id: int) -> ClienteModel:
        cliente = self._editable(cliente_id)
        self._validar_documento(datos, cliente.id)
        for atributo, valor in datos.items():
            setattr(cliente, atributo, valor)
        if cliente.fecha_consentimiento is None:
            self._consentir(cliente, usuario_id)
        self.repo.guardar(cliente)
        self._auditar(usuario_id, "cliente_editado", cliente_id)
        return cliente

    def cambiar_estado(self, cliente_id: int, activo: bool, usuario_id: int) -> ClienteModel:
        cliente = self._editable(cliente_id)
        cliente.activo = activo
        self.repo.guardar(cliente)
        self._auditar(usuario_id, "cliente_estado", cliente_id)
        return cliente

    def anonimizar(self, cliente_id: int, usuario_id: int) -> ClienteModel:
        """Borra los datos personales y conserva las ventas. No se puede deshacer."""
        cliente = self._editable(cliente_id)
        cliente.identificacion = f"{ANONIMO}-{cliente.id}"
        cliente.nombres = cliente.correo = cliente.telefono = cliente.direccion = ANONIMO
        cliente.fecha_nacimiento = None
        cliente.activo = False
        cliente.anonimizado = True
        self.repo.guardar(cliente)
        self._auditar(usuario_id, "cliente_anonimizado", cliente_id)
        return cliente

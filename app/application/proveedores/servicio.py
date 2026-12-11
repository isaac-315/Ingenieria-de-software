from dataclasses import asdict

from app.domain.proveedores.proveedor import DatosProveedor, ProveedorNoEncontrado
from app.persistence.proveedores.models import ProveedorModel
from app.persistence.proveedores.repositorio import ProveedorRepositorio


class ProveedorServicio:
    def __init__(self, repositorio: ProveedorRepositorio):
        self.repositorio = repositorio

    def _buscar(self, proveedor_id: int):
        registro = self.repositorio.buscar(proveedor_id)
        if registro is None:
            raise ProveedorNoEncontrado
        return registro

    def registrar(self, datos: DatosProveedor):
        return self.repositorio.guardar(ProveedorModel(**asdict(datos), activo=True))

    def listar(self, activo: bool | None, limite: int, desplazamiento: int):
        return self.repositorio.listar(activo, limite, desplazamiento)

    def consultar(self, proveedor_id: int):
        return self.repositorio.a_dominio(self._buscar(proveedor_id))

    def editar(self, proveedor_id: int, datos: DatosProveedor):
        registro = self._buscar(proveedor_id)
        for atributo, valor in asdict(datos).items():
            setattr(registro, atributo, valor)
        return self.repositorio.guardar(registro)

    def cambiar_estado(self, proveedor_id: int, activo: bool):
        registro = self._buscar(proveedor_id)
        registro.activo = activo
        return self.repositorio.guardar(registro)

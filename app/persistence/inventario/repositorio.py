from sqlalchemy import select

from app.domain.inventario.reglas import ErrorInventario
from app.persistence.inventario.models import Producto


class InventarioRepositorio:
    def __init__(self, db):
        self.db = db

    def producto(self, id, bloquear=False):
        consulta = select(Producto).where(Producto.id == id)
        if bloquear:
            consulta = consulta.with_for_update()
        producto = self.db.scalar(consulta)
        if producto is None:
            raise ErrorInventario("Producto no encontrado", 404)
        return producto

    def guardar(self, *registros):
        self.db.add_all(registros)
        self.db.flush()

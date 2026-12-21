from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.persistence.inventario.models import Categoria, Producto


class CatalogoRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def categoria(self, categoria_id: int) -> Categoria | None:
        return self.db.get(Categoria, categoria_id)

    def categoria_por_nombre(self, nombre: str) -> Categoria | None:
        consulta = select(Categoria).where(func.lower(Categoria.nombre) == nombre.lower())
        return self.db.scalars(consulta).first()

    def categorias(self) -> list[Categoria]:
        return list(self.db.scalars(select(Categoria).order_by(Categoria.nombre)))

    def por_codigo(self, codigo: str) -> Producto | None:
        """El código de barras tiene prioridad sobre el código interno."""
        encontrado = self.db.scalar(select(Producto).where(Producto.codigo_barras == codigo))
        return encontrado or self.db.scalar(select(Producto).where(Producto.codigo == codigo))

    def productos(self, texto, categoria_id, activo, limite, desplazamiento) -> list[Producto]:
        consulta = select(Producto).order_by(Producto.id)
        if texto:
            consulta = consulta.where(or_(
                Producto.descripcion.icontains(texto, autoescape=True),
                Producto.codigo.icontains(texto, autoescape=True),
            ))
        if categoria_id is not None:
            consulta = consulta.where(Producto.categoria_id == categoria_id)
        if activo is not None:
            consulta = consulta.where(Producto.activo == activo)
        return list(self.db.scalars(consulta.offset(desplazamiento).limit(limite)))

    def guardar(self, *registros) -> None:
        self.db.add_all(registros)
        self.db.flush()

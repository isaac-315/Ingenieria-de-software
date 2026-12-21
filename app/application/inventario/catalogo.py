from app.application.configuracion.bitacora import registrar_evento
from app.domain.inventario.reglas import ErrorInventario
from app.persistence.inventario.catalogo import CatalogoRepositorio
from app.persistence.inventario.models import Categoria, Producto
from app.persistence.inventario.repositorio import InventarioRepositorio
from app.persistence.proveedores.models import ProveedorModel


class CatalogoServicio:
    def __init__(self, repositorio: CatalogoRepositorio):
        self.repo = repositorio
        self.db = repositorio.db

    def validar_relaciones(self, categoria_id: int | None, proveedor_id: int | None) -> None:
        if categoria_id is not None and self.repo.categoria(categoria_id) is None:
            raise ErrorInventario("Categoría no encontrada", 404)
        if proveedor_id is not None and self.db.get(ProveedorModel, proveedor_id) is None:
            raise ErrorInventario("Proveedor no encontrado", 404)

    def _validar_nombre(self, nombre: str, categoria_id: int | None = None) -> None:
        existente = self.repo.categoria_por_nombre(nombre)
        if existente is not None and existente.id != categoria_id:
            raise ErrorInventario("La categoría ya existe")

    def crear_categoria(self, nombre: str, descripcion: str) -> Categoria:
        self._validar_nombre(nombre)
        categoria = Categoria(nombre=nombre, descripcion=descripcion)
        self.repo.guardar(categoria)
        return categoria

    def editar_categoria(self, categoria_id: int, nombre: str, descripcion: str) -> Categoria:
        categoria = self.repo.categoria(categoria_id)
        if categoria is None:
            raise ErrorInventario("Categoría no encontrada", 404)
        self._validar_nombre(nombre, categoria_id)
        categoria.nombre = nombre
        categoria.descripcion = descripcion
        self.repo.guardar(categoria)
        return categoria

    def buscar_para_venta(self, codigo: str) -> Producto:
        producto = self.repo.por_codigo(codigo)
        if producto is None or not producto.activo:
            raise ErrorInventario("Producto no encontrado", 404)
        return producto

    def editar_producto(self, producto_id: int, datos: dict, usuario_id: int) -> Producto:
        producto = InventarioRepositorio(self.db).producto(producto_id, bloquear=True)
        self.validar_relaciones(datos["categoria_id"], datos["proveedor_id"])
        for atributo, valor in datos.items():
            setattr(producto, atributo, valor)
        self.repo.guardar(producto)
        registrar_evento(self.db, usuario_id, "producto_editado", "producto", producto_id)
        return producto

    def cambiar_estado(self, producto_id: int, activo: bool, usuario_id: int) -> Producto:
        producto = InventarioRepositorio(self.db).producto(producto_id, bloquear=True)
        registrar_evento(
            self.db, usuario_id, "producto_estado", "producto", producto_id, producto.activo, activo
        )
        producto.activo = activo
        self.repo.guardar(producto)
        return producto

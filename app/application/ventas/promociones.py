from datetime import date
from decimal import Decimal

from app.application.configuracion.bitacora import registrar_evento
from app.domain.fechas import hoy_local
from app.domain.ventas.promociones import calcular_descuento
from app.domain.ventas.reglas import ErrorVenta
from app.persistence.inventario.models import Categoria, Producto
from app.persistence.ventas.promociones import PromocionModel, PromocionRepositorio


class PromocionServicio:
    def __init__(self, repositorio: PromocionRepositorio):
        self.repo = repositorio

    def _alcance(self, modelo, ids: list[int], mensaje: str) -> list:
        encontrados = self.repo.seleccionar(modelo, ids)
        if len(encontrados) != len(set(ids)):
            raise ErrorVenta(mensaje, 404)
        return encontrados

    def crear(self, datos: dict, usuario_id: int) -> PromocionModel:
        productos = self._alcance(Producto, datos.pop("productos"), "Producto no encontrado")
        categorias = self._alcance(Categoria, datos.pop("categorias"), "Categoría no encontrada")
        promocion = PromocionModel(**datos, activa=True, productos=productos, categorias=categorias)
        self.repo.guardar(promocion)
        registrar_evento(
            self.repo.db, usuario_id, "promocion_creada", "promocion", promocion.id,
            nuevo=f"{promocion.tipo} {promocion.valor}",
        )
        return promocion

    def cambiar_estado(self, promocion_id: int, activa: bool, usuario_id: int) -> PromocionModel:
        promocion = self.repo.buscar(promocion_id)
        if promocion is None:
            raise ErrorVenta("Promoción no encontrada", 404)
        registrar_evento(
            self.repo.db, usuario_id, "promocion_estado", "promocion", promocion_id,
            promocion.activa, activa,
        )
        promocion.activa = activa
        self.repo.guardar(promocion)
        return promocion

    def listar(self, vigentes: bool) -> list[PromocionModel]:
        return self.repo.listar(hoy_local() if vigentes else None)


class CalculadoraDescuentos:
    """Aplica la promoción vigente que más conviene al cliente; no son acumulables."""

    def __init__(self, repositorio: PromocionRepositorio, dia: date):
        self.promociones = [
            (p, {x.id for x in p.productos}, {x.id for x in p.categorias})
            for p in repositorio.listar(dia)
        ]

    def descuento(self, producto: Producto, cantidad: Decimal) -> Decimal:
        return max(
            (
                calcular_descuento(p.tipo, p.valor, cantidad, producto.precio)
                for p, productos, categorias in self.promociones
                if producto.id in productos or producto.categoria_id in categorias
            ),
            default=Decimal("0.00"),
        )

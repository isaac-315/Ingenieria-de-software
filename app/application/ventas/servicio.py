from datetime import UTC, date, datetime
from secrets import token_hex

from app.application.caja.servicio import CajaServicio
from app.application.inventario.servicio import InventarioServicio
from app.domain.ventas.reglas import (
    ErrorVenta,
    EstadoVenta,
    calcular_subtotal_linea,
    calcular_totales,
)
from app.persistence.caja.repositorio import CajaRepositorio
from app.persistence.clientes.repositorio import ClienteRepositorio
from app.persistence.inventario.repositorio import InventarioRepositorio
from app.persistence.ventas.models import DetalleVentaModel, VentaModel
from app.persistence.ventas.repositorio import VentaRepositorio


class VentaServicio:
    def __init__(self, repositorio: VentaRepositorio):
        self.repo = repositorio
        self.db = repositorio.db

    def registrar_venta(self, entrada, usuario_id: int) -> VentaModel:
        if entrada.cliente_id is not None:
            cliente = ClienteRepositorio(self.db).buscar(entrada.cliente_id)
            if cliente is None:
                raise ErrorVenta("Cliente no encontrado", 404)
            if not cliente.activo:
                raise ErrorVenta("El cliente está inactivo", 409)

        fecha = datetime.now(UTC)
        numero_comprobante = entrada.numero_comprobante
        if numero_comprobante is not None:
            if self.repo.buscar_por_comprobante(numero_comprobante) is not None:
                raise ErrorVenta("Número de comprobante ya registrado", 409)
        else:
            numero_comprobante = f"VTA-{fecha:%Y%m%d%H%M%S}-{token_hex(3).upper()}"

        caja = CajaServicio(CajaRepositorio(self.db))
        sesion = caja.sesion_para_venta(usuario_id)

        inventario_repo = InventarioRepositorio(self.db)
        inventario_servicio = InventarioServicio(inventario_repo)

        productos = {
            pid: inventario_repo.producto(pid, bloquear=True)
            for pid in sorted({linea.producto_id for linea in entrada.detalles})
        }

        detalles = []
        for linea in entrada.detalles:
            producto = productos[linea.producto_id]
            subtotal_linea = calcular_subtotal_linea(linea.cantidad, producto.precio)
            detalles.append(
                DetalleVentaModel(
                    producto_id=producto.id,
                    cantidad=linea.cantidad,
                    precio_unitario=producto.precio,
                    subtotal=subtotal_linea,
                )
            )

        subtotal, iva, total = calcular_totales([d.subtotal for d in detalles])
        venta = VentaModel(
            numero_comprobante=numero_comprobante,
            cliente_id=entrada.cliente_id,
            usuario_id=usuario_id,
            sesion_caja_id=sesion.id,
            fecha=fecha,
            subtotal=subtotal,
            iva=iva,
            total=total,
            metodo_pago=entrada.metodo_pago,
            estado=EstadoVenta.COMPLETADA,
            detalles=detalles,
        )
        self.repo.guardar(venta)
        caja.registrar_venta(sesion, venta)

        for detalle in detalles:
            inventario_servicio.registrar_venta_o_devolucion(
                detalle.producto_id,
                detalle.cantidad,
                usuario_id,
                documento=venta.numero_comprobante,
                devolucion=False,
            )

        return venta

    def anular_venta(self, venta_id: int, usuario_id: int) -> VentaModel:
        venta = self.repo.buscar(venta_id, bloquear=True)
        if venta is None:
            raise ErrorVenta("Venta no encontrada", 404)
        if venta.estado != EstadoVenta.COMPLETADA:
            raise ErrorVenta("La venta ya se encuentra anulada", 409)

        CajaServicio(CajaRepositorio(self.db)).registrar_anulacion(venta, usuario_id)

        inventario_repo = InventarioRepositorio(self.db)
        inventario_servicio = InventarioServicio(inventario_repo)

        for pid in sorted({detalle.producto_id for detalle in venta.detalles}):
            inventario_repo.producto(pid, bloquear=True)

        venta.estado = EstadoVenta.ANULADA
        for detalle in venta.detalles:
            inventario_servicio.registrar_venta_o_devolucion(
                detalle.producto_id,
                detalle.cantidad,
                usuario_id,
                documento=venta.numero_comprobante,
                devolucion=True,
            )

        self.repo.guardar(venta)
        return venta

    def consultar(self, venta_id: int) -> VentaModel:
        venta = self.repo.buscar(venta_id)
        if venta is None:
            raise ErrorVenta("Venta no encontrada", 404)
        return venta

    def listar(
        self,
        fecha: date | None = None,
        desde: date | None = None,
        hasta: date | None = None,
        cliente_id: int | None = None,
        estado: EstadoVenta | None = None,
        limite: int = 50,
        desplazamiento: int = 0,
    ) -> list[VentaModel]:
        return self.repo.listar(
            fecha=fecha,
            desde=desde,
            hasta=hasta,
            cliente_id=cliente_id,
            estado=estado,
            limite=limite,
            desplazamiento=desplazamiento,
        )

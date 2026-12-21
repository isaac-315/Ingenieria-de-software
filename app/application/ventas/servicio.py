from datetime import UTC, date, datetime
from decimal import Decimal
from secrets import token_hex

from app.application.caja.servicio import CajaServicio
from app.application.configuracion.bitacora import registrar_evento
from app.application.inventario.servicio import InventarioServicio
from app.application.ventas.facturacion import FacturacionServicio
from app.application.ventas.promociones import CalculadoraDescuentos
from app.domain.fechas import hoy_local
from app.domain.ventas.reglas import (
    MAXIMO_EN_ESPERA,
    ErrorVenta,
    EstadoVenta,
    MetodoPago,
    calcular_subtotal_linea,
    calcular_totales,
    calcular_vuelto,
    validar_suma_pagos,
)
from app.persistence.caja.models import SesionCajaModel
from app.persistence.caja.repositorio import CajaRepositorio
from app.persistence.clientes.repositorio import ClienteRepositorio
from app.persistence.inventario.repositorio import InventarioRepositorio
from app.persistence.ventas.comprobantes import ComprobanteRepositorio
from app.persistence.ventas.models import DetalleVentaModel, PagoModel, VentaModel
from app.persistence.ventas.promociones import PromocionRepositorio
from app.persistence.ventas.repositorio import VentaRepositorio


class VentaServicio:
    """Orden de bloqueo: venta, sesión de caja, productos y secuencia del comprobante."""

    def __init__(self, repositorio: VentaRepositorio):
        self.repo = repositorio
        self.db = repositorio.db
        self.caja = CajaServicio(CajaRepositorio(self.db))
        self.inventario = InventarioServicio(InventarioRepositorio(self.db))
        self.facturacion = FacturacionServicio(ComprobanteRepositorio(self.db))

    def _validar_cliente(self, cliente_id: int | None) -> None:
        if cliente_id is None:
            return
        cliente = ClienteRepositorio(self.db).buscar(cliente_id)
        if cliente is None:
            raise ErrorVenta("Cliente no encontrado", 404)
        if not cliente.activo:
            raise ErrorVenta("El cliente está inactivo", 409)

    def _numero(self, solicitado: str | None, fecha: datetime) -> str:
        if solicitado is None:
            return f"VTA-{fecha:%Y%m%d%H%M%S}-{token_hex(3).upper()}"
        if self.repo.buscar_por_comprobante(solicitado) is not None:
            raise ErrorVenta("Número de comprobante ya registrado", 409)
        return solicitado

    def _asignar_detalles(self, venta: VentaModel, lineas) -> None:
        """Calcula cada línea con el precio, el IVA y las promociones del momento."""
        productos = {
            pid: self.inventario.repo.producto(pid, bloquear=True)
            for pid in sorted({linea.producto_id for linea in lineas})
        }
        promociones = CalculadoraDescuentos(PromocionRepositorio(self.db), hoy_local())
        detalles = []
        for linea in lineas:
            producto = productos[linea.producto_id]
            if not producto.activo:
                raise ErrorVenta(f"El producto {producto.codigo} está inactivo", 409)
            descuento = promociones.descuento(producto, linea.cantidad)
            detalles.append(
                DetalleVentaModel(
                    producto_id=producto.id,
                    cantidad=linea.cantidad,
                    precio_unitario=producto.precio,
                    descuento=descuento,
                    tarifa_iva=producto.tarifa_iva,
                    subtotal=calcular_subtotal_linea(linea.cantidad, producto.precio) - descuento,
                )
            )
        venta.detalles = detalles
        venta.descuento = sum((d.descuento for d in detalles), Decimal("0.00"))
        venta.subtotal, venta.iva, venta.total = calcular_totales(
            (d.subtotal, d.tarifa_iva) for d in detalles
        )

    def _asignar_pagos(self, venta: VentaModel, entrada) -> None:
        if entrada.pagos:
            validar_suma_pagos([pago.valor for pago in entrada.pagos], venta.total)
            venta.pagos = [
                PagoModel(
                    metodo=pago.metodo, valor=pago.valor,
                    vuelto=calcular_vuelto(pago.valor, pago.recibido),
                    ultimos_digitos=pago.ultimos_digitos, referencia=pago.referencia,
                    numero_aprobacion=pago.numero_aprobacion,
                )
                for pago in entrada.pagos
            ]
        else:
            venta.pagos = [
                PagoModel(metodo=entrada.metodo_pago, valor=venta.total, vuelto=Decimal("0.00"))
            ]
        metodos = {pago.metodo for pago in venta.pagos}
        venta.metodo_pago = metodos.pop() if len(metodos) == 1 else MetodoPago.MIXTO

    def _cobrar(self, venta: VentaModel, sesion: SesionCajaModel, entrada, usuario_id: int) -> None:
        """Pagos, caja, stock, kardex y factura pendiente en la misma transacción (AD-02, AD-03)."""
        self._asignar_pagos(venta, entrada)
        venta.estado = EstadoVenta.COMPLETADA
        self.repo.guardar(venta)
        self.caja.registrar_venta(sesion, venta)
        for detalle in venta.detalles:
            self.inventario.registrar_venta_o_devolucion(
                detalle.producto_id,
                detalle.cantidad,
                usuario_id,
                documento=venta.numero_comprobante,
                devolucion=False,
            )
        self.facturacion.emitir_factura(venta)

    def _nueva(self, entrada, sesion: SesionCajaModel, usuario_id: int) -> VentaModel:
        fecha = datetime.now(UTC)
        return VentaModel(
            numero_comprobante=self._numero(entrada.numero_comprobante, fecha),
            cliente_id=entrada.cliente_id,
            usuario_id=usuario_id,
            sesion_caja_id=sesion.id,
            fecha=fecha,
        )

    def registrar_venta(self, entrada, usuario_id: int) -> VentaModel:
        self._validar_cliente(entrada.cliente_id)
        sesion = self.caja.sesion_para_venta(usuario_id)
        venta = self._nueva(entrada, sesion, usuario_id)
        self._asignar_detalles(venta, entrada.detalles)
        self._cobrar(venta, sesion, entrada, usuario_id)
        return venta

    def suspender(self, entrada, usuario_id: int) -> VentaModel:
        """Guarda la venta en espera sin afectar al stock ni a la caja."""
        self._validar_cliente(entrada.cliente_id)
        sesion = self.caja.sesion_para_venta(usuario_id)
        if self.caja.repo.ventas_en_espera(sesion.id) >= MAXIMO_EN_ESPERA:
            raise ErrorVenta(f"Solo puede haber {MAXIMO_EN_ESPERA} ventas en espera por caja", 409)
        venta = self._nueva(entrada, sesion, usuario_id)
        self._asignar_detalles(venta, entrada.detalles)
        venta.metodo_pago = "pendiente"
        venta.estado = EstadoVenta.EN_ESPERA
        self.repo.guardar(venta)
        return venta

    def _en_espera(self, venta_id: int, usuario_id: int) -> tuple[VentaModel, SesionCajaModel]:
        venta = self.repo.buscar(venta_id, bloquear=True)
        if venta is None:
            raise ErrorVenta("Venta no encontrada", 404)
        if venta.estado != EstadoVenta.EN_ESPERA:
            raise ErrorVenta("La venta no está en espera", 409)
        sesion = self.caja.sesion_para_venta(usuario_id)
        if venta.sesion_caja_id != sesion.id:
            raise ErrorVenta("La venta en espera pertenece a otra caja", 403)
        return venta, sesion

    def cobrar_en_espera(self, venta_id: int, entrada, usuario_id: int) -> VentaModel:
        venta, sesion = self._en_espera(venta_id, usuario_id)
        self._validar_cliente(venta.cliente_id)
        # Sin líneas nuevas se recalcula la venta: precios o promociones pudieron cambiar.
        self._asignar_detalles(venta, entrada.detalles or list(venta.detalles))
        venta.fecha = datetime.now(UTC)
        self._cobrar(venta, sesion, entrada, usuario_id)
        return venta

    def cancelar(self, venta_id: int, usuario_id: int) -> VentaModel:
        venta, _ = self._en_espera(venta_id, usuario_id)
        venta.estado = EstadoVenta.CANCELADA
        self.repo.guardar(venta)
        return venta

    def anular_venta(self, venta_id: int, usuario_id: int, motivo: str) -> VentaModel:
        """Solo se anula con nota de crédito: la venta y la factura originales se conservan."""
        venta = self.repo.buscar(venta_id, bloquear=True)
        if venta is None:
            raise ErrorVenta("Venta no encontrada", 404)
        if venta.estado == EstadoVenta.ANULADA:
            raise ErrorVenta("La venta ya se encuentra anulada", 409)
        if venta.estado != EstadoVenta.COMPLETADA:
            raise ErrorVenta("Solo se puede anular una venta cobrada", 409)

        self.caja.registrar_anulacion(venta, usuario_id)
        for pid in sorted({detalle.producto_id for detalle in venta.detalles}):
            self.inventario.repo.producto(pid, bloquear=True)

        venta.estado = EstadoVenta.ANULADA
        for detalle in venta.detalles:
            self.inventario.registrar_venta_o_devolucion(
                detalle.producto_id,
                detalle.cantidad,
                usuario_id,
                documento=venta.numero_comprobante,
                devolucion=True,
            )
        self.repo.guardar(venta)
        self.facturacion.emitir_nota_credito(venta, motivo)
        registrar_evento(self.db, usuario_id, "venta_anulada", "venta", venta.id, nuevo=motivo)
        return venta

    def ticket(self, venta_id: int) -> bytes:
        venta = self.consultar(venta_id)
        if venta.estado not in (EstadoVenta.COMPLETADA, EstadoVenta.ANULADA):
            raise ErrorVenta("La venta aún no se ha cobrado", 409)
        return self.facturacion.ticket(venta)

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

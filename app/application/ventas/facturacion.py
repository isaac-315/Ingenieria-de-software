from datetime import UTC, datetime
from secrets import randbelow

from sqlalchemy import select

from app.application.configuracion.parametros import ParametroServicio
from app.application.ventas.puertos import SriGateway
from app.domain.fechas import ZONA_LOCAL, en_utc
from app.domain.ventas.facturacion import (
    CONSUMIDOR_FINAL, INTERVALO_REINTENTO, PLAZO_ALERTA, TIPO_IDENTIFICACION_SRI, Comprador, Emisor,
    EstadoComprobante, SriNoDisponible, TipoComprobante, generar_clave_acceso,
)
from app.domain.ventas.reglas import ErrorVenta
from app.integration.ventas.ticket import generar_ticket
from app.integration.ventas.xml_sri import generar_factura, generar_nota_credito
from app.persistence.clientes.models import ClienteModel
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio
from app.persistence.inventario.models import Producto
from app.persistence.ventas.comprobantes import ComprobanteModel, ComprobanteRepositorio, OutboxModel
from app.persistence.ventas.models import VentaModel


class FacturacionServicio:
    def __init__(self, repositorio: ComprobanteRepositorio):
        self.repo = repositorio
        self.db = repositorio.db
        self.parametros = ParametroServicio(ConfiguracionRepositorio(self.db))

    def _emisor(self) -> Emisor:
        valor = self.parametros.valor
        return Emisor(
            ruc=valor("negocio_ruc"), razon_social=valor("negocio_razon_social"),
            direccion=valor("negocio_direccion"), establecimiento=valor("sri_establecimiento"),
            punto_emision=valor("sri_punto_emision"), ambiente=valor("sri_ambiente"),
        )

    def _comprador(self, venta: VentaModel) -> Comprador:
        if venta.cliente_id is None:
            return CONSUMIDOR_FINAL
        cliente = self.db.get(ClienteModel, venta.cliente_id)
        if cliente.anonimizado:
            return CONSUMIDOR_FINAL
        return Comprador(
            TIPO_IDENTIFICACION_SRI[cliente.tipo_documento], cliente.identificacion, cliente.nombres
        )

    def _productos(self, venta: VentaModel) -> dict[int, Producto]:
        ids = {detalle.producto_id for detalle in venta.detalles}
        return {p.id: p for p in self.db.scalars(select(Producto).where(Producto.id.in_(ids)))}

    def _emitir(self, tipo: TipoComprobante, generar, **relacion) -> ComprobanteModel:
        """Guarda el comprobante y su tarea de envío; el llamador controla la transacción."""
        ahora = datetime.now(UTC)
        fecha = ahora.astimezone(ZONA_LOCAL).date()
        emisor = self._emisor()
        serie = f"{emisor.establecimiento}-{emisor.punto_emision}"
        secuencial = self.repo.siguiente_secuencial(f"{tipo}-{emisor.ambiente}-{serie}")
        clave = generar_clave_acceso(fecha, tipo, emisor, secuencial, f"{randbelow(10**8):08d}")
        comprobante = ComprobanteModel(
            tipo=tipo, numeracion=f"{serie}-{secuencial:09d}", clave_acceso=clave,
            xml=generar(emisor, clave, secuencial, fecha), estado=EstadoComprobante.PENDIENTE,
            fecha_emision=ahora, **relacion,
        )
        self.repo.guardar(comprobante)
        self.repo.guardar(OutboxModel(
            comprobante_id=comprobante.id, estado="pendiente", creado=ahora, intentos=0,
            proximo_intento=ahora,
        ))
        return comprobante

    def emitir_factura(self, venta: VentaModel) -> ComprobanteModel:
        version = self.parametros.valor("sri_version_factura")
        comprador, productos = self._comprador(venta), self._productos(venta)
        return self._emitir(
            TipoComprobante.FACTURA,
            lambda emisor, clave, secuencial, fecha: generar_factura(
                version, emisor, comprador, clave, secuencial, fecha, venta, productos
            ),
            venta_id=venta.id,
        )

    def emitir_nota_credito(self, venta: VentaModel, motivo: str) -> ComprobanteModel | None:
        factura = self.repo.factura(venta.id)
        if factura is None:  # Venta anterior a la facturación electrónica.
            return None
        version = self.parametros.valor("sri_version_nota_credito")
        comprador, productos = self._comprador(venta), self._productos(venta)
        fecha_factura = en_utc(factura.fecha_emision).astimezone(ZONA_LOCAL).date()
        return self._emitir(
            TipoComprobante.NOTA_CREDITO,
            lambda emisor, clave, secuencial, fecha: generar_nota_credito(
                version, emisor, comprador, clave, secuencial, fecha, venta, productos,
                factura.numeracion, fecha_factura, motivo,
            ),
            origen_id=factura.id,
        )

    def _procesar(self, tarea: OutboxModel, sri: SriGateway) -> None:
        comprobante = tarea.comprobante
        origen = comprobante.origen
        if origen is not None and origen.estado == EstadoComprobante.PENDIENTE:
            # El SRI rechazaría la nota de crédito de una factura aún sin autorizar.
            tarea.proximo_intento = datetime.now(UTC) + INTERVALO_REINTENTO
            return
        if origen is not None and origen.estado == EstadoComprobante.NO_AUTORIZADO:
            comprobante.estado = EstadoComprobante.NO_AUTORIZADO
            comprobante.mensaje = "La factura de origen no fue autorizada"
            tarea.estado = "procesado"
            return
        tarea.intentos += 1
        try:
            respuesta = sri.enviar(comprobante.clave_acceso, comprobante.xml)
        except SriNoDisponible as error:
            comprobante.mensaje = (str(error) or "SRI no disponible")[:300]
            tarea.proximo_intento = datetime.now(UTC) + INTERVALO_REINTENTO
            return
        comprobante.mensaje = respuesta.mensaje[:300]
        tarea.estado = "procesado"
        if respuesta.autorizado:
            comprobante.estado = EstadoComprobante.AUTORIZADO
            comprobante.numero_autorizacion = respuesta.numero_autorizacion
            comprobante.fecha_autorizacion = datetime.now(UTC)
        else:
            comprobante.estado = EstadoComprobante.NO_AUTORIZADO

    def procesar_pendientes(self, sri: SriGateway, limite: int = 50) -> int:
        """Confirma cada comprobante por separado: un fallo no deshace los ya enviados."""
        corte = datetime.now(UTC)
        procesados = 0
        while procesados < limite and (tarea := self.repo.siguiente_tarea(corte)) is not None:
            try:
                self._procesar(tarea, sri)
                self.db.commit()
            except Exception:
                self.db.rollback()
                raise
            procesados += 1
        return procesados

    def consultar(self, comprobante_id: int) -> ComprobanteModel:
        comprobante = self.repo.buscar(comprobante_id)
        if comprobante is None:
            raise ErrorVenta("Comprobante no encontrado", 404)
        return comprobante

    def listar(self, estado, atrasados: bool, limite: int, desplazamiento: int):
        corte = datetime.now(UTC) - PLAZO_ALERTA if atrasados else None
        return self.repo.listar(estado, corte, limite, desplazamiento)

    def ticket(self, venta: VentaModel) -> bytes:
        return generar_ticket(
            venta, self._productos(venta), self._emisor(), self.repo.factura(venta.id)
        )

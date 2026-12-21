from datetime import UTC, datetime
from decimal import Decimal

from app.application.configuracion.bitacora import registrar_evento
from app.application.configuracion.parametros import ParametroServicio
from app.domain.caja.reglas import (
    EFECTIVO, SALIDAS, ErrorCaja, EstadoSesion, TipoMovimiento, calcular_conteo,
    calcular_efectivo_esperado, es_efectivo, requiere_autorizacion,
)
from app.persistence.caja.models import CierreCajaModel, MovimientoCajaModel, SesionCajaModel
from app.persistence.caja.repositorio import CajaRepositorio
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio


class CajaServicio:
    def __init__(self, repositorio: CajaRepositorio):
        self.repo = repositorio

    def abrir(self, usuario_id: int, fondo_inicial: Decimal) -> SesionCajaModel:
        if self.repo.en_uso(usuario_id) is not None:
            raise ErrorCaja("El usuario ya tiene una sesión de caja abierta")
        sesion = SesionCajaModel(
            usuario_id=usuario_id, fondo_inicial=fondo_inicial,
            estado=EstadoSesion.ABIERTA, apertura=datetime.now(UTC),
        )
        self.repo.guardar(sesion)
        return sesion

    def actual(self, usuario_id: int) -> SesionCajaModel:
        sesion = self.repo.en_uso(usuario_id)
        if sesion is None:
            raise ErrorCaja("No tiene una sesión de caja abierta", 404)
        return sesion

    def consultar(
        self, sesion_id: int, usuario_id: int, administrador: bool, bloquear: bool = False
    ) -> SesionCajaModel:
        sesion = self.repo.buscar(sesion_id, bloquear=bloquear)
        if sesion is None:
            raise ErrorCaja("Sesión de caja no encontrada", 404)
        if sesion.usuario_id != usuario_id and not administrador:
            raise ErrorCaja("La sesión pertenece a otro cajero", 403)
        return sesion

    def listar(self, usuario_id, administrador, estado=None, limite=50, desplazamiento=0):
        return self.repo.listar(
            None if administrador else usuario_id, estado, limite, desplazamiento
        )

    def movimientos(self, sesion_id, usuario_id, administrador) -> list[MovimientoCajaModel]:
        self.consultar(sesion_id, usuario_id, administrador)
        return self.repo.movimientos(sesion_id)

    def _efectivo(self, sesion: SesionCajaModel) -> Decimal:
        return calcular_efectivo_esperado(
            sesion.fondo_inicial,
            ((m.tipo, m.metodo_pago, m.monto) for m in self.repo.movimientos(sesion.id)),
        )

    def _mover(self, sesion, tipo, metodo_pago, monto, usuario_id, motivo, venta_id=None):
        """El llamador mantiene el bloqueo de la sesión y controla la transacción."""
        if sesion.estado != EstadoSesion.ABIERTA:
            raise ErrorCaja("La sesión de caja no está abierta")
        if tipo in SALIDAS and es_efectivo(metodo_pago) and monto > self._efectivo(sesion):
            raise ErrorCaja("No hay efectivo suficiente en la caja")
        movimiento = MovimientoCajaModel(
            sesion_id=sesion.id, venta_id=venta_id, usuario_id=usuario_id, tipo=tipo,
            metodo_pago=metodo_pago, monto=monto, motivo=motivo, fecha=datetime.now(UTC),
        )
        self.repo.guardar(movimiento)
        return movimiento

    def registrar_movimiento(
        self, sesion_id, tipo, monto, motivo, usuario_id, administrador
    ) -> MovimientoCajaModel:
        sesion = self.consultar(sesion_id, usuario_id, administrador, bloquear=True)
        return self._mover(sesion, tipo, EFECTIVO, monto, usuario_id, motivo)

    def sesion_para_venta(self, usuario_id: int) -> SesionCajaModel:
        """Bloquea la sesión para que no pueda cerrarse mientras se registra la venta."""
        sesion = self.repo.en_uso(usuario_id, bloquear=True)
        if sesion is None:
            raise ErrorCaja("Debe abrir una sesión de caja antes de vender")
        if sesion.estado != EstadoSesion.ABIERTA:
            raise ErrorCaja("La caja está en arqueo y no admite ventas")
        return sesion

    def registrar_venta(self, sesion: SesionCajaModel, venta) -> None:
        for pago in venta.pagos:
            self._mover(
                sesion, TipoMovimiento.VENTA, pago.metodo, pago.valor,
                venta.usuario_id, venta.numero_comprobante, venta.id,
            )

    def registrar_anulacion(self, venta, usuario_id: int) -> None:
        """El dinero sale de la caja de la venta o, si ya cerró, de la caja de quien anula."""
        sesion = None
        if venta.sesion_caja_id is not None:
            sesion = self.repo.buscar(venta.sesion_caja_id, bloquear=True)
        if sesion is None or sesion.estado != EstadoSesion.ABIERTA:
            sesion = self.repo.en_uso(usuario_id, bloquear=True)
        if sesion is None or sesion.estado != EstadoSesion.ABIERTA:
            if any(es_efectivo(pago.metodo) for pago in venta.pagos):
                raise ErrorCaja("Debe abrir una sesión de caja para devolver el efectivo")
            return
        for pago in venta.pagos:
            self._mover(
                sesion, TipoMovimiento.ANULACION, pago.metodo, pago.valor,
                usuario_id, venta.numero_comprobante, venta.id,
            )

    def iniciar_arqueo(self, sesion_id, usuario_id, administrador) -> SesionCajaModel:
        sesion = self.consultar(sesion_id, usuario_id, administrador, bloquear=True)
        if sesion.estado != EstadoSesion.ABIERTA:
            raise ErrorCaja("Solo una sesión abierta puede pasar a arqueo")
        if self.repo.ventas_en_espera(sesion.id):
            raise ErrorCaja("Cobre o cancele las ventas en espera antes del arqueo")
        sesion.estado = EstadoSesion.EN_ARQUEO
        self.repo.guardar(sesion)
        return sesion

    def cerrar(self, sesion_id, conteo, observacion, usuario_id, administrador) -> CierreCajaModel:
        sesion = self.consultar(sesion_id, usuario_id, administrador, bloquear=True)
        if sesion.estado != EstadoSesion.EN_ARQUEO:
            raise ErrorCaja("Debe iniciar el arqueo antes de cerrar la caja")
        contado = calcular_conteo(conteo)
        esperado = self._efectivo(sesion)
        diferencia = contado - esperado
        parametros = ParametroServicio(ConfiguracionRepositorio(self.repo.db))
        excede = requiere_autorizacion(diferencia, parametros.decimal("caja_umbral_diferencia"))
        if excede and not observacion:
            raise ErrorCaja("La diferencia supera el umbral: ingrese una observación", 422)
        cierre = CierreCajaModel(
            sesion_id=sesion.id, efectivo_esperado=esperado, efectivo_contado=contado,
            diferencia=diferencia, observacion=observacion, fecha=datetime.now(UTC),
            conteo=[{"denominacion": str(d), "cantidad": c} for d, c in conteo],
        )
        sesion.estado = EstadoSesion.PENDIENTE if excede else EstadoSesion.CERRADA
        self.repo.guardar(cierre)
        return cierre

    def autorizar(self, sesion_id: int, administrador_id: int) -> CierreCajaModel:
        sesion = self.consultar(sesion_id, administrador_id, True, bloquear=True)
        if sesion.estado != EstadoSesion.PENDIENTE:
            raise ErrorCaja("La sesión no está pendiente de autorización")
        sesion.estado = EstadoSesion.CERRADA
        sesion.cierre.autorizador_id = administrador_id
        sesion.cierre.autorizacion = datetime.now(UTC)
        self.repo.guardar(sesion)
        registrar_evento(
            self.repo.db, administrador_id, "cierre_autorizado", "sesion_caja", sesion.id,
            nuevo=sesion.cierre.diferencia,
        )
        return sesion.cierre

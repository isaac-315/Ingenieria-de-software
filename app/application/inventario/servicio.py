from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from app.application.configuracion.parametros import ParametroServicio
from app.application.inventario.catalogo import CatalogoServicio
from app.domain.inventario.reglas import ErrorInventario, costo_promedio, nuevo_stock
from app.domain.proveedores.pedido import EstadoPedido
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio
from app.persistence.database import settings
from app.persistence.inventario.catalogo import CatalogoRepositorio
from app.persistence.inventario.models import Alerta, Lote, Movimiento, Precio, Producto, Recepcion
from app.persistence.proveedores.models import ProveedorModel
from app.persistence.proveedores.repositorio_pedidos import PedidoRepositorio


class InventarioServicio:
    def __init__(self, repositorio):
        self.repo = repositorio
        self.db = repositorio.db

    def crear_producto(self, datos):
        CatalogoServicio(CatalogoRepositorio(self.db)).validar_relaciones(
            datos["categoria_id"], datos["proveedor_id"]
        )
        if datos["tarifa_iva"] is None:
            parametros = ParametroServicio(ConfiguracionRepositorio(self.db))
            datos["tarifa_iva"] = parametros.decimal("iva_general")
        formato = datos.pop("formato")
        codigo_barras = datos.pop("codigo_barras")
        codigo_barras = codigo_barras or f"SIGEM-{datos['codigo']}"
        producto = Producto(**datos, codigo_barras=codigo_barras, formato=formato, stock=0, costo=0)
        self.repo.guardar(producto)
        return producto

    def precio(self, id, precio, usuario_id):
        producto = self.repo.producto(id, bloquear=True)
        if producto.precio != precio:
            self.repo.guardar(Precio(
                producto_id=id, anterior=producto.precio, precio=precio,
                fecha=datetime.now(UTC).date(), usuario_id=usuario_id,
            ))
            producto.precio = precio
        return producto

    def movimiento(self, producto, tipo, cantidad, usuario_id, documento, *,
                   motivo=None, autorizador_id=None, permitir_negativo=False):
        """El llamador mantiene el bloqueo del producto y controla la transacción."""
        previo = producto.stock
        producto.stock = nuevo_stock(previo, cantidad, permitir_negativo)
        registro = Movimiento(
            producto_id=producto.id, tipo=tipo, cantidad=cantidad, previo=previo,
            resultante=producto.stock, usuario_id=usuario_id, documento=documento,
            motivo=motivo, autorizador_id=autorizador_id, fecha=datetime.now(UTC),
        )
        self.repo.guardar(registro)
        if producto.stock <= producto.minimo and producto.stock < previo:
            self.repo.guardar(Alerta(movimiento_id=registro.id))
        return registro

    def ajustar(self, producto_id, cantidad, motivo, documento, usuario, administrador):
        producto = self.repo.producto(producto_id, bloquear=True)
        requiere = abs(cantidad) > 10 or abs(cantidad) * producto.costo > Decimal("20")
        if requiere and not administrador:
            raise ErrorInventario("El ajuste requiere autorización de un administrador", 403)
        return self.movimiento(
            producto, "ajuste", cantidad, usuario, documento, motivo=motivo,
            autorizador_id=usuario if requiere else None,
        )

    def registrar_venta_o_devolucion(self, producto_id, cantidad, usuario_id, documento, *, devolucion=False):
        """Registra el movimiento dentro de la sesión y transacción del módulo de ventas."""
        if cantidad <= 0:
            raise ErrorInventario("La cantidad debe ser positiva", 422)
        producto = self.repo.producto(producto_id, bloquear=True)
        return self.movimiento(
            producto,
            "devolucion" if devolucion else "venta",
            cantidad if devolucion else -cantidad,
            usuario_id, documento,
            permitir_negativo=not devolucion and settings.INVENTARIO_PERMITIR_VENTA_SIN_STOCK,
        )

    def recibir(self, entrada, usuario_id):
        proveedor = self.db.get(ProveedorModel, entrada.proveedor_id)
        if proveedor is None:
            raise ErrorInventario("Proveedor no encontrado", 404)
        pedido = None
        detalles = {}
        if entrada.pedido_id is not None:
            pedido = PedidoRepositorio(self.db).buscar(entrada.pedido_id, bloquear=True)
            if pedido is None or pedido.proveedor_id != proveedor.id:
                raise ErrorInventario("Pedido no encontrado para este proveedor", 404)
            if pedido.estado not in (EstadoPedido.ENVIADA, EstadoPedido.PARCIAL):
                raise ErrorInventario("El pedido no admite recepciones")
            detalles = {detalle.id: detalle for detalle in pedido.detalles}

        productos = {
            id: self.repo.producto(id, bloquear=True)
            for id in sorted({linea.producto_id for linea in entrada.lineas})
        }
        recepcion = Recepcion(
            referencia=entrada.referencia, proveedor_id=proveedor.id, pedido_id=entrada.pedido_id,
            factura=entrada.factura, usuario_id=usuario_id, fecha=datetime.now(UTC),
        )
        self.repo.guardar(recepcion)
        for linea in entrada.lineas:
            producto = productos[linea.producto_id]
            if producto.perecible and linea.caducidad is None:
                raise ErrorInventario("Un producto perecible requiere fecha de caducidad", 422)
            if pedido is not None:
                detalle = detalles.get(linea.detalle_pedido_id)
                if (detalle is None or detalle.producto != producto.descripcion
                        or detalle.recibida + linea.cantidad > detalle.cantidad):
                    raise ErrorInventario("La línea no coincide con el pedido o excede lo pendiente")
                detalle.recibida += linea.cantidad
            elif linea.detalle_pedido_id is not None:
                raise ErrorInventario("La línea de pedido requiere un pedido", 422)
            producto.costo = costo_promedio(
                producto.stock, producto.costo, linea.cantidad, linea.costo_unitario,
            )
            self.movimiento(producto, "recepcion", linea.cantidad, usuario_id, recepcion.referencia)
            self.repo.guardar(Lote(
                recepcion_id=recepcion.id, producto_id=producto.id, lote=linea.lote,
                caducidad=linea.caducidad, ubicacion=linea.ubicacion,
                cantidad=linea.cantidad, costo=linea.costo_unitario,
            ))
        pendientes = {id: d.cantidad - d.recibida for id, d in detalles.items()}
        if pedido is not None:
            pedido.estado = EstadoPedido.PARCIAL if any(pendientes.values()) else EstadoPedido.RECIBIDA
        return {"id": recepcion.id, "estado_pedido": pedido.estado if pedido else None, "pendientes": pendientes}

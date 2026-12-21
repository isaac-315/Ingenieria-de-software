"""Genera los XML de factura y nota de crédito con la estructura del SRI, sin firmar."""

from datetime import date
from decimal import Decimal
from xml.etree.ElementTree import Element, SubElement, tostring

from app.domain.ventas.facturacion import CODIGO_SRI, Comprador, Emisor, TipoComprobante
from app.domain.ventas.reglas import agrupar_iva, calcular_iva


CODIGO_TARIFA = {0: "0", 12: "2", 14: "3", 15: "4", 5: "5", 8: "8"}
FORMA_PAGO = {"efectivo": "01", "tarjeta": "19", "transferencia": "20"}


def _agregar(padre: Element, **valores) -> None:
    for nombre, valor in valores.items():
        SubElement(padre, nombre).text = str(valor)


def _raiz(nombre: str, version: str, tipo, emisor: Emisor, clave: str, secuencial: int) -> Element:
    raiz = Element(nombre, id="comprobante", version=version)
    _agregar(
        SubElement(raiz, "infoTributaria"),
        ambiente=emisor.ambiente, tipoEmision="1", razonSocial=emisor.razon_social,
        ruc=emisor.ruc, claveAcceso=clave, codDoc=CODIGO_SRI[tipo], estab=emisor.establecimiento,
        ptoEmi=emisor.punto_emision, secuencial=f"{secuencial:09d}", dirMatriz=emisor.direccion,
    )
    return raiz


def _totales(padre: Element, detalles) -> None:
    impuestos = SubElement(padre, "totalConImpuestos")
    for tarifa, (base, iva) in agrupar_iva((d.subtotal, d.tarifa_iva) for d in detalles).items():
        _agregar(
            SubElement(impuestos, "totalImpuesto"),
            codigo="2", codigoPorcentaje=CODIGO_TARIFA[int(tarifa)], baseImponible=base, valor=iva,
        )


def _detalles(raiz: Element, detalles, productos: dict, etiqueta_codigo: str) -> None:
    contenedor = SubElement(raiz, "detalles")
    for detalle in detalles:
        producto = productos[detalle.producto_id]
        linea = SubElement(contenedor, "detalle")
        _agregar(
            linea,
            **{etiqueta_codigo: producto.codigo}, descripcion=producto.descripcion,
            cantidad=detalle.cantidad, precioUnitario=detalle.precio_unitario,
            descuento=detalle.descuento, precioTotalSinImpuesto=detalle.subtotal,
        )
        _agregar(
            SubElement(SubElement(linea, "impuestos"), "impuesto"),
            codigo="2", codigoPorcentaje=CODIGO_TARIFA[int(detalle.tarifa_iva)],
            tarifa=Decimal(detalle.tarifa_iva).normalize().to_integral_value(),
            baseImponible=detalle.subtotal,
            valor=calcular_iva(detalle.subtotal, detalle.tarifa_iva),
        )


def _texto(raiz: Element) -> str:
    return '<?xml version="1.0" encoding="UTF-8"?>' + tostring(raiz, encoding="unicode")


def generar_factura(
    version: str, emisor: Emisor, comprador: Comprador, clave: str, secuencial: int, fecha: date,
    venta, productos: dict,
) -> str:
    raiz = _raiz("factura", version, TipoComprobante.FACTURA, emisor, clave, secuencial)
    info = SubElement(raiz, "infoFactura")
    _agregar(
        info,
        fechaEmision=f"{fecha:%d/%m/%Y}", obligadoContabilidad="NO",
        tipoIdentificacionComprador=comprador.tipo_identificacion,
        razonSocialComprador=comprador.nombre, identificacionComprador=comprador.identificacion,
        totalSinImpuestos=venta.subtotal, totalDescuento=venta.descuento,
    )
    _totales(info, venta.detalles)
    _agregar(info, propina="0.00", importeTotal=venta.total, moneda="DOLAR")
    pagos = SubElement(info, "pagos")
    for pago in venta.pagos:
        _agregar(SubElement(pagos, "pago"), formaPago=FORMA_PAGO[pago.metodo], total=pago.valor)
    _detalles(raiz, venta.detalles, productos, "codigoPrincipal")
    return _texto(raiz)


def generar_nota_credito(
    version: str, emisor: Emisor, comprador: Comprador, clave: str, secuencial: int, fecha: date,
    venta, productos: dict, numero_factura: str, fecha_factura: date, motivo: str,
) -> str:
    raiz = _raiz("notaCredito", version, TipoComprobante.NOTA_CREDITO, emisor, clave, secuencial)
    info = SubElement(raiz, "infoNotaCredito")
    _agregar(
        info,
        fechaEmision=f"{fecha:%d/%m/%Y}", tipoIdentificacionComprador=comprador.tipo_identificacion,
        razonSocialComprador=comprador.nombre, identificacionComprador=comprador.identificacion,
        obligadoContabilidad="NO", codDocModificado=CODIGO_SRI[TipoComprobante.FACTURA],
        numDocModificado=numero_factura, fechaEmisionDocSustento=f"{fecha_factura:%d/%m/%Y}",
        totalSinImpuestos=venta.subtotal, valorModificacion=venta.total, moneda="DOLAR",
    )
    _totales(info, venta.detalles)
    _agregar(info, motivo=motivo)
    _detalles(raiz, venta.detalles, productos, "codigoInterno")
    return _texto(raiz)

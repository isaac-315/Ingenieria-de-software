from io import BytesIO

from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from app.domain.fechas import ZONA_LOCAL, en_utc


ANCHO = 80 * mm
MARGEN = 4 * mm
LINEA = 4.2 * mm


def generar_ticket(venta, productos: dict, emisor, factura) -> bytes:
    """Ticket de 80 mm en PDF. No incluye datos personales del cliente."""
    izquierda, derecha = [], []

    def fila(texto="", valor=""):
        izquierda.append(texto)
        derecha.append(str(valor))

    fila(emisor.razon_social[:42])
    fila(f"RUC {emisor.ruc}")
    fila(f"Venta {venta.numero_comprobante}")
    if factura is not None:
        fila(f"Factura {factura.numeracion}")
    fila(f"{en_utc(venta.fecha).astimezone(ZONA_LOCAL):%d/%m/%Y %H:%M}")
    if venta.estado == "anulada":
        fila("*** VENTA ANULADA ***")
    fila()
    for detalle in venta.detalles:
        fila(productos[detalle.producto_id].descripcion[:42])
        fila(f"  {detalle.cantidad.normalize():f} x {detalle.precio_unitario}",
             detalle.subtotal + detalle.descuento)
        if detalle.descuento:
            fila("  Descuento", -detalle.descuento)
    fila()
    fila("Subtotal", venta.subtotal)
    fila("IVA", venta.iva)
    fila("TOTAL USD", venta.total)
    for pago in venta.pagos:
        tarjeta = f" ****{pago.ultimos_digitos}" if pago.ultimos_digitos else ""
        fila(f"{pago.metodo.capitalize()}{tarjeta}", pago.valor)
        if pago.vuelto:
            fila("Vuelto", pago.vuelto)

    salida = BytesIO()
    alto = 2 * MARGEN + LINEA * len(izquierda)
    lienzo = Canvas(salida, pagesize=(ANCHO, alto))
    lienzo.setTitle(f"Ticket {venta.numero_comprobante}")
    lienzo.setFont("Helvetica", 8)
    for i, (texto, valor) in enumerate(zip(izquierda, derecha), start=1):
        y = alto - MARGEN - i * LINEA + 1 * mm
        lienzo.drawString(MARGEN, y, texto)
        lienzo.drawRightString(ANCHO - MARGEN, y, valor)
    lienzo.save()
    return salida.getvalue()

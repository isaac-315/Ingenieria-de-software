from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.application.proveedores.pedidos import importe


def generar_pdf(pedido, proveedor):
    archivo = BytesIO()
    documento = SimpleDocTemplate(archivo, title=f"Orden de pedido {pedido.id}")
    estilos = getSampleStyleSheet()
    normal = estilos["Normal"]
    filas = [["Producto", "Cantidad", "Costo unitario", "Subtotal"]]
    total = 0
    for detalle in pedido.detalles:
        subtotal = importe(detalle.cantidad, detalle.costo_unitario)
        total += subtotal
        filas.append([
            Paragraph(escape(detalle.producto), normal),
            f"{detalle.cantidad:f}", f"{detalle.costo_unitario:.2f}", f"{subtotal:.2f}",
        ])
    filas.append(["Total USD", "", "", f"{total:.2f}"])
    tabla = Table(filas, colWidths=[220, 65, 90, 90], repeatRows=1)
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("LINEABOVE", (0, -1), (-1, -1), 0.5, colors.grey),
    ]))
    documento.build([
        Paragraph(f"Orden de pedido {pedido.id}", estilos["Title"]),
        Paragraph(f"Proveedor: {escape(proveedor.razon_social)}", normal),
        Paragraph(f"RUC: {proveedor.ruc} | Fecha: {pedido.fecha:%d/%m/%Y}", normal),
        Spacer(1, 14),
        tabla,
    ])
    return archivo.getvalue()

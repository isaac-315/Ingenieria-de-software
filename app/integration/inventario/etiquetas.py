from io import BytesIO

from reportlab.graphics.barcode import createBarcodeDrawing
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas


def generar_etiquetas(productos, ancho, alto):
    archivo = BytesIO()
    ancho, alto = ancho * mm, alto * mm
    pdf = Canvas(archivo, pagesize=(ancho, alto))
    margen = 3 * mm
    for producto in productos:
        descripcion = producto.descripcion
        tamano = min(8, 8 * (ancho - 2 * margen) / max(1, stringWidth(descripcion, "Helvetica", 8)))
        pdf.setFont("Helvetica", tamano)
        pdf.drawString(margen, alto - margen - 8, descripcion)
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(margen, alto - margen - 19, f"${producto.precio:.2f} / {producto.unidad}")
        dibujo = createBarcodeDrawing(
            producto.formato, value=producto.codigo_barras, humanReadable=True,
        )
        escala = min((ancho - 2 * margen) / dibujo.width, (alto - 28 - margen) / dibujo.height)
        pdf.saveState()
        pdf.translate((ancho - dibujo.width * escala) / 2, margen)
        pdf.scale(escala, escala)
        dibujo.drawOn(pdf, 0, 0)
        pdf.restoreState()
        pdf.showPage()
    pdf.save()
    return archivo.getvalue()

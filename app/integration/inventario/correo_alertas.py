"""Procesa avisos pendientes. Ejecutar periódicamente, por ejemplo, cada minuto."""

import os
from datetime import UTC, datetime
from email.message import EmailMessage
from smtplib import SMTP

from sqlalchemy import select

from app.persistence.database import SessionLocal
from app.persistence.inventario.models import Alerta, Movimiento, Producto


def enviar_alertas():
    servidor = os.environ["SIGEM_SMTP_HOST"]
    puerto = int(os.environ.get("SIGEM_SMTP_PORT", "587"))
    remitente = os.environ["SIGEM_SMTP_FROM"]
    destinatario = os.environ["SIGEM_BODEGA_EMAIL"]
    usuario = os.environ.get("SIGEM_SMTP_USER")
    with SessionLocal() as db:
        consulta = (
            select(Alerta, Movimiento, Producto)
            .join(Movimiento, Movimiento.id == Alerta.movimiento_id)
            .join(Producto, Producto.id == Movimiento.producto_id)
            .where(Alerta.enviada.is_(None))
            .order_by(Alerta.id)
            .limit(50)
            .with_for_update(of=Alerta, skip_locked=True)
        )
        pendientes = db.execute(consulta).all()
        if not pendientes:
            return
        with SMTP(servidor, puerto, timeout=10) as smtp:
            smtp.starttls()
            if usuario:
                smtp.login(usuario, os.environ["SIGEM_SMTP_PASSWORD"])
            for alerta, movimiento, producto in pendientes:
                mensaje = EmailMessage()
                mensaje["From"] = remitente
                mensaje["To"] = destinatario
                mensaje["Subject"] = "SIGEM: stock bajo"
                mensaje.set_content(
                    f"{producto.descripcion}: stock {movimiento.resultante} "
                    f"(mínimo {producto.minimo}). Documento: {movimiento.documento}."
                )
                smtp.send_message(mensaje)
                alerta.enviada = datetime.now(UTC)
        db.commit()


if __name__ == "__main__":
    enviar_alertas()

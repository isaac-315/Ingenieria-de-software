"""Envía los comprobantes pendientes cada minuto: python -m app.procesar_comprobantes

Un comprobante que falla se reintenta a los 5 minutos. Use --una-vez para una sola pasada.
"""

import logging
import sys
from time import sleep

from app.application.ventas.facturacion import FacturacionServicio
from app.integration.ventas.sri_simulado import SriSimulado
from app.persistence.database import SessionLocal
from app.persistence.ventas.comprobantes import ComprobanteRepositorio


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            with SessionLocal() as db:
                servicio = FacturacionServicio(ComprobanteRepositorio(db))
                logging.info("Comprobantes procesados: %s", servicio.procesar_pendientes(SriSimulado()))
                atrasados = len(servicio.listar(None, True, 100, 0))
                if atrasados:
                    logging.warning("Comprobantes con más de 24 horas pendientes: %s", atrasados)
        except Exception:
            logging.exception("No se pudieron procesar los comprobantes")
        if "--una-vez" in sys.argv:
            return
        sleep(60)


if __name__ == "__main__":
    main()

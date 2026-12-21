from typing import Protocol

from app.domain.ventas.facturacion import RespuestaSri


class SriGateway(Protocol):
    """Los adaptadores de integración implementan esta interfaz (SDD 4.2)."""

    def enviar(self, clave_acceso: str, xml: str) -> RespuestaSri:
        """Lanza SriNoDisponible si el servicio no responde."""

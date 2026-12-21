from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.application.proveedores.pedidos import PedidoServicio
from app.domain.proveedores.pedido import EstadoPedido
from app.integration.proveedores.pdf_pedido import generar_pdf
from app.persistence.database import get_db
from app.persistence.proveedores.repositorio_pedidos import PedidoRepositorio
from app.presentation.inventario.acceso import autenticar
from app.presentation.proveedores.esquemas_pedido import (
    CambioPedido, FacturaEntrada, HistorialSalida, PedidoEntrada, PedidoSalida, RecepcionEntrada,
)


router = APIRouter(
    prefix="/api/pedidos-proveedor", tags=["Pedidos a proveedores"],
    dependencies=[Depends(autenticar)],
    responses={
        404: {"description": "Proveedor, pedido o factura no encontrados"},
        409: {"description": "La operación contradice el estado o los datos del pedido"},
    },
)


def servicio_pedidos(db: Annotated[Session, Depends(get_db)]) -> PedidoServicio:
    return PedidoServicio(PedidoRepositorio(db))


Servicio = Annotated[PedidoServicio, Depends(servicio_pedidos)]


@router.post("", status_code=201, response_model=PedidoSalida)
def crear_pedido(entrada: PedidoEntrada, servicio: Servicio):
    return servicio.crear(entrada.proveedor_id, [detalle.model_dump() for detalle in entrada.detalles])


@router.get("", response_model=HistorialSalida)
def consultar_historial(
    servicio: Servicio, proveedor_id: int | None = None, desde: date | None = None,
    hasta: date | None = None, estado: EstadoPedido | None = None,
):
    """Filtra por fecha del pedido. El total comprado se calcula sobre cantidades recibidas."""
    if desde is not None and hasta is not None and desde > hasta:
        raise HTTPException(status_code=422, detail="La fecha inicial debe preceder a la final")
    return servicio.historial(proveedor_id, desde, hasta, estado)


@router.get("/{pedido_id}", response_model=PedidoSalida)
def consultar_pedido(pedido_id: int, servicio: Servicio):
    return servicio.consultar(pedido_id)


@router.patch("/{pedido_id}/estado", response_model=PedidoSalida)
def cambiar_estado(pedido_id: int, entrada: CambioPedido, servicio: Servicio):
    return servicio.cambiar_estado(pedido_id, entrada.estado)


@router.post("/{pedido_id}/recepciones", response_model=PedidoSalida)
def registrar_recepcion(pedido_id: int, entrada: RecepcionEntrada, servicio: Servicio):
    return servicio.recepcion(pedido_id, entrada.cantidades)


@router.post("/{pedido_id}/facturas", status_code=201, response_model=PedidoSalida)
def registrar_factura(pedido_id: int, entrada: FacturaEntrada, servicio: Servicio):
    return servicio.registrar_factura(pedido_id, entrada.model_dump())


@router.patch("/{pedido_id}/facturas/{factura_id}/pagada", response_model=PedidoSalida)
def pagar_factura(pedido_id: int, factura_id: int, servicio: Servicio):
    return servicio.pagar_factura(pedido_id, factura_id)


@router.get(
    "/{pedido_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def descargar_pedido(pedido_id: int, servicio: Servicio):
    pedido = servicio.consultar(pedido_id)
    proveedor = servicio.repo.proveedor(pedido.proveedor_id)
    return Response(
        generar_pdf(pedido, proveedor), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="pedido-{pedido.id}.pdf"'},
    )

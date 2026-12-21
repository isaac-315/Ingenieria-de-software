from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.application.ventas.facturacion import FacturacionServicio
from app.domain.ventas.facturacion import EstadoComprobante, TipoComprobante
from app.integration.ventas.sri_simulado import SriSimulado
from app.persistence.database import get_db
from app.persistence.ventas.comprobantes import ComprobanteRepositorio
from app.presentation.inventario.acceso import requerir_perfiles


router = APIRouter(
    prefix="/api/facturacion/comprobantes", tags=["Facturación"],
    dependencies=[Depends(requerir_perfiles("Administrador"))],
)
NO_ENCONTRADO = {404: {"description": "Comprobante no encontrado"}}


class ComprobanteSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: TipoComprobante
    venta_id: int | None
    origen_id: int | None
    numeracion: str
    clave_acceso: str
    estado: EstadoComprobante
    fecha_emision: datetime
    fecha_autorizacion: datetime | None
    numero_autorizacion: str | None
    mensaje: str | None


class ResultadoEnvio(BaseModel):
    procesados: int


def crear_servicio(db: Annotated[Session, Depends(get_db)]) -> FacturacionServicio:
    return FacturacionServicio(ComprobanteRepositorio(db))


Servicio = Annotated[FacturacionServicio, Depends(crear_servicio)]


@router.get("", response_model=list[ComprobanteSalida], summary="Listar comprobantes electrónicos")
def listar(
    servicio: Servicio,
    estado: EstadoComprobante | None = None,
    atrasados: Annotated[
        bool, Query(description="Solo los que llevan más de 24 horas pendientes")
    ] = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    return servicio.listar(estado, atrasados, limite, desplazamiento)


@router.post(
    "/procesar", response_model=ResultadoEnvio, summary="Enviar ahora los comprobantes pendientes",
    description="Usa un SRI simulado: las autorizaciones no tienen validez legal. "
                "El envío periódico lo hace `python -m app.procesar_comprobantes`.",
)
def procesar(servicio: Servicio):
    return {"procesados": servicio.procesar_pendientes(SriSimulado())}


@router.get(
    "/{comprobante_id}", response_model=ComprobanteSalida,
    responses=NO_ENCONTRADO, summary="Consultar comprobante",
)
def consultar(comprobante_id: int, servicio: Servicio):
    return servicio.consultar(comprobante_id)


@router.get(
    "/{comprobante_id}/xml", response_class=Response, summary="Descargar el XML sin firmar",
    responses={**NO_ENCONTRADO, 200: {"content": {"application/xml": {}}}},
)
def descargar_xml(comprobante_id: int, servicio: Servicio):
    return Response(servicio.consultar(comprobante_id).xml, media_type="application/xml")

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.application.reportes.servicio import ReporteServicio
from app.domain.reportes.reglas import ErrorReporte
from app.persistence.database import get_db
from app.persistence.reportes.repositorio import ReporteRepositorio
from app.presentation.inventario.acceso import requerir_perfiles
from app.presentation.reportes.esquemas import (
    CierreReporte, ClienteReporte, InventarioValorizado, ProductoVendido, ResumenVentas,
)
from app.presentation.transaccion import ejecutar


administrador = requerir_perfiles("Administrador")
AUDITORIA = ErrorReporte("No se pudo registrar la consulta en la bitácora", 409)
router = APIRouter(
    prefix="/api/reportes",
    tags=["Reportes"],
    dependencies=[Depends(administrador)],
)


def crear_servicio(db: Annotated[Session, Depends(get_db)]) -> ReporteServicio:
    return ReporteServicio(ReporteRepositorio(db))


Servicio = Annotated[ReporteServicio, Depends(crear_servicio)]


@router.get(
    "/ventas", response_model=ResumenVentas, summary="Resumen de ventas del período",
    description="Los totales solo incluyen ventas completadas.",
)
def resumen_ventas(desde: date, hasta: date, servicio: Servicio):
    return servicio.resumen_ventas(desde, hasta)


@router.get(
    "/ventas/csv", response_class=Response, summary="Exportar las ventas del período a CSV",
    responses={200: {"content": {"text/csv": {}}}},
)
def exportar_ventas(
    desde: date, hasta: date, servicio: Servicio, usuario=Depends(administrador)
):
    contenido = ejecutar(
        servicio.repo.db, lambda: servicio.exportar_ventas(desde, hasta, usuario.id), AUDITORIA
    )
    return Response(
        contenido,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="ventas_{desde}_{hasta}.csv"'},
    )


@router.get(
    "/productos-mas-vendidos", response_model=list[ProductoVendido],
    summary="Productos más vendidos por cantidad", description="El importe no incluye IVA.",
)
def productos_mas_vendidos(
    desde: date, hasta: date, servicio: Servicio,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
):
    return servicio.productos_mas_vendidos(desde, hasta, limite)


@router.get(
    "/clientes", response_model=list[ClienteReporte], summary="Clientes con más compras",
    description="La consulta queda en la bitácora porque muestra datos personales.",
)
def mejores_clientes(
    desde: date, hasta: date, servicio: Servicio, usuario=Depends(administrador),
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
):
    return ejecutar(
        servicio.repo.db,
        lambda: servicio.mejores_clientes(desde, hasta, limite, usuario.id), AUDITORIA,
    )


@router.get(
    "/inventario", response_model=InventarioValorizado,
    summary="Inventario valorizado al costo promedio",
)
def inventario_valorizado(servicio: Servicio):
    return servicio.inventario_valorizado()


@router.get(
    "/cierres-caja", response_model=list[CierreReporte],
    summary="Cierres de caja y diferencias del período",
)
def cierres_caja(desde: date, hasta: date, servicio: Servicio):
    return servicio.cierres_caja(desde, hasta)

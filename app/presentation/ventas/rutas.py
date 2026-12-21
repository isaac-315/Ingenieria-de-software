from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.inventario.catalogo import CatalogoServicio
from app.application.ventas.servicio import VentaServicio
from app.domain.ventas.reglas import ErrorVenta, EstadoVenta
from app.persistence.database import get_db
from app.persistence.inventario.catalogo import CatalogoRepositorio
from app.persistence.ventas.models import VentaModel
from app.persistence.ventas.repositorio import VentaRepositorio
from app.presentation.inventario.acceso import autenticar_ventas, requerir_perfiles
from app.presentation.inventario.rutas_catalogo import ProductoSalida
from app.presentation.ventas.esquemas import (
    AnulacionEntrada, CobroEnEspera, SuspensionEntrada, VentaEntrada, VentaSalida,
)


router = APIRouter(
    prefix="/api/ventas",
    tags=["Ventas"],
    dependencies=[Depends(autenticar_ventas)],
)
DB = Annotated[Session, Depends(get_db)]
NO_ENCONTRADA = {404: {"description": "Venta no encontrada"}}
CONFLICTO = {409: {"description": "Conflicto de negocio o stock insuficiente"}}


def escribir(db: Session, operacion):
    try:
        resultado = operacion(VentaServicio(VentaRepositorio(db)))
        db.commit()
        if isinstance(resultado, VentaModel):
            db.refresh(resultado)
        return resultado
    except IntegrityError as error:
        db.rollback()
        raise ErrorVenta("El comprobante ya existe o la relación no es válida", 409) from error
    except Exception:
        db.rollback()
        raise


@router.post("", response_model=VentaSalida, status_code=201, responses=CONFLICTO)
def registrar_venta(entrada: VentaEntrada, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.registrar_venta(entrada, usuario.id))


@router.get(
    "/productos/{codigo}", response_model=ProductoSalida,
    responses={404: {"description": "Producto no encontrado"}},
    summary="Buscar un producto por código de barras o código interno",
)
def buscar_producto(codigo: str, db: DB):
    return CatalogoServicio(CatalogoRepositorio(db)).buscar_para_venta(codigo)


@router.post(
    "/espera", response_model=VentaSalida, status_code=201, responses=CONFLICTO,
    summary="Poner una venta en espera", description="Máximo cinco por sesión de caja.",
)
def suspender_venta(entrada: SuspensionEntrada, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.suspender(entrada, usuario.id))


@router.get("", response_model=list[VentaSalida])
def listar_ventas(
    db: DB,
    fecha: date | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    cliente_id: int | None = None,
    estado: EstadoVenta | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    servicio = VentaServicio(VentaRepositorio(db))
    return servicio.listar(
        fecha=fecha,
        desde=desde,
        hasta=hasta,
        cliente_id=cliente_id,
        estado=estado,
        limite=limite,
        desplazamiento=desplazamiento,
    )


@router.get("/{venta_id}", response_model=VentaSalida, responses=NO_ENCONTRADA)
def consultar_venta(venta_id: int, db: DB):
    return VentaServicio(VentaRepositorio(db)).consultar(venta_id)


@router.get(
    "/{venta_id}/ticket", response_class=Response, summary="Descargar el ticket en PDF",
    responses={**NO_ENCONTRADA, **CONFLICTO, 200: {"content": {"application/pdf": {}}}},
)
def descargar_ticket(venta_id: int, db: DB):
    return Response(
        VentaServicio(VentaRepositorio(db)).ticket(venta_id), media_type="application/pdf"
    )


@router.post(
    "/{venta_id}/cobro", response_model=VentaSalida, responses={**NO_ENCONTRADA, **CONFLICTO},
    summary="Reanudar y cobrar una venta en espera",
)
def cobrar_en_espera(
    venta_id: int, entrada: CobroEnEspera, db: DB, usuario=Depends(autenticar_ventas)
):
    return escribir(db, lambda servicio: servicio.cobrar_en_espera(venta_id, entrada, usuario.id))


@router.patch(
    "/{venta_id}/cancelar", response_model=VentaSalida, responses={**NO_ENCONTRADA, **CONFLICTO},
    summary="Cancelar una venta en espera",
)
def cancelar_venta(venta_id: int, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.cancelar(venta_id, usuario.id))


@router.patch(
    "/{venta_id}/anular",
    response_model=VentaSalida,
    responses={**NO_ENCONTRADA, **CONFLICTO},
    summary="Anular una venta con nota de crédito (administrador)",
)
def anular_venta(
    venta_id: int,
    db: DB,
    entrada: AnulacionEntrada | None = None,
    usuario=Depends(requerir_perfiles("Administrador")),
):
    motivo = (entrada or AnulacionEntrada()).motivo
    return escribir(db, lambda servicio: servicio.anular_venta(venta_id, usuario.id, motivo))

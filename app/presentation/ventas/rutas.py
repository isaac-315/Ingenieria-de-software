from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.ventas.servicio import VentaServicio
from app.domain.ventas.reglas import ErrorVenta, EstadoVenta
from app.persistence.database import get_db
from app.persistence.ventas.models import VentaModel
from app.persistence.ventas.repositorio import VentaRepositorio
from app.presentation.inventario.acceso import autenticar_ventas
from app.presentation.ventas.esquemas import VentaEntrada, VentaSalida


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


@router.patch(
    "/{venta_id}/anular",
    response_model=VentaSalida,
    responses={**NO_ENCONTRADA, **CONFLICTO},
)
def anular_venta(venta_id: int, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.anular_venta(venta_id, usuario.id))

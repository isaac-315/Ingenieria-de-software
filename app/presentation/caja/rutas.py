from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.caja.servicio import CajaServicio
from app.domain.caja.reglas import ErrorCaja, EstadoSesion
from app.persistence.caja.repositorio import CajaRepositorio
from app.persistence.database import get_db
from app.presentation.caja.esquemas import (
    AperturaEntrada, CierreEntrada, CierreSalida, MovimientoEntrada, MovimientoSalida, SesionSalida,
)
from app.presentation.inventario.acceso import (
    autenticar_ventas, es_administrador, requerir_perfiles,
)


router = APIRouter(
    prefix="/api/caja/sesiones", tags=["Caja"], dependencies=[Depends(autenticar_ventas)]
)
DB = Annotated[Session, Depends(get_db)]
ERRORES = {
    403: {"description": "Sin permiso sobre la sesión"},
    404: {"description": "Sesión de caja no encontrada"},
    409: {"description": "El estado de la caja no permite la operación"},
}


def escribir(db: Session, operacion):
    try:
        resultado = operacion(CajaServicio(CajaRepositorio(db)))
        db.commit()
        db.refresh(resultado)
        return resultado
    except IntegrityError as error:
        db.rollback()
        raise ErrorCaja("El usuario ya tiene una sesión abierta o la caja ya fue cerrada") from error
    except Exception:
        db.rollback()
        raise


@router.post(
    "", response_model=SesionSalida, status_code=201,
    responses={409: ERRORES[409]}, summary="Abrir caja con fondo inicial",
)
def abrir(entrada: AperturaEntrada, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.abrir(usuario.id, entrada.fondo_inicial))


@router.get(
    "", response_model=list[SesionSalida], summary="Listar sesiones",
    description="El administrador ve todas las sesiones; el cajero, solo las suyas.",
)
def listar(
    db: DB,
    usuario=Depends(autenticar_ventas),
    estado: EstadoSesion | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    servicio = CajaServicio(CajaRepositorio(db))
    return servicio.listar(usuario.id, es_administrador(usuario), estado, limite, desplazamiento)


@router.get(
    "/actual", response_model=SesionSalida,
    responses={404: ERRORES[404]}, summary="Consultar mi sesión en uso",
)
def actual(db: DB, usuario=Depends(autenticar_ventas)):
    return CajaServicio(CajaRepositorio(db)).actual(usuario.id)


@router.get(
    "/{sesion_id}/movimientos", response_model=list[MovimientoSalida],
    responses={403: ERRORES[403], 404: ERRORES[404]}, summary="Listar movimientos de la sesión",
)
def movimientos(sesion_id: int, db: DB, usuario=Depends(autenticar_ventas)):
    servicio = CajaServicio(CajaRepositorio(db))
    return servicio.movimientos(sesion_id, usuario.id, es_administrador(usuario))


@router.post(
    "/{sesion_id}/movimientos", response_model=MovimientoSalida, status_code=201,
    responses=ERRORES, summary="Registrar ingreso o egreso de efectivo",
)
def registrar_movimiento(
    sesion_id: int, entrada: MovimientoEntrada, db: DB, usuario=Depends(autenticar_ventas)
):
    return escribir(db, lambda servicio: servicio.registrar_movimiento(
        sesion_id, entrada.tipo, entrada.monto, entrada.motivo,
        usuario.id, es_administrador(usuario),
    ))


@router.patch(
    "/{sesion_id}/arqueo", response_model=SesionSalida, responses=ERRORES,
    summary="Iniciar arqueo", description="Bloquea nuevas ventas y movimientos en la sesión.",
)
def iniciar_arqueo(sesion_id: int, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.iniciar_arqueo(
        sesion_id, usuario.id, es_administrador(usuario),
    ))


@router.post(
    "/{sesion_id}/cierre", response_model=CierreSalida, status_code=201, responses=ERRORES,
    summary="Cerrar caja con el conteo por denominación",
    description="Si la diferencia supera el umbral, exige una observación y queda "
                "pendiente de autorización del administrador.",
)
def cerrar(sesion_id: int, entrada: CierreEntrada, db: DB, usuario=Depends(autenticar_ventas)):
    conteo = [(linea.denominacion, linea.cantidad) for linea in entrada.conteo]
    return escribir(db, lambda servicio: servicio.cerrar(
        sesion_id, conteo, entrada.observacion, usuario.id, es_administrador(usuario),
    ))


@router.patch(
    "/{sesion_id}/autorizacion", response_model=CierreSalida, responses=ERRORES,
    summary="Autorizar un cierre con diferencia (administrador)",
)
def autorizar(sesion_id: int, db: DB, usuario=Depends(requerir_perfiles("Administrador"))):
    return escribir(db, lambda servicio: servicio.autorizar(sesion_id, usuario.id))

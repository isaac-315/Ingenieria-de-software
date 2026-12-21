from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.clientes.servicio import ClienteServicio
from app.application.ventas.servicio import VentaServicio
from app.domain.clientes.reglas import ErrorCliente
from app.persistence.clientes.models import ClienteModel
from app.persistence.clientes.repositorio import ClienteRepositorio
from app.persistence.database import get_db
from app.persistence.ventas.repositorio import VentaRepositorio
from app.presentation.clientes.esquemas import ClienteEntrada, ClienteSalida, EstadoCliente
from app.presentation.inventario.acceso import autenticar_ventas, requerir_perfiles
from app.presentation.ventas.esquemas import VentaSalida


router = APIRouter(
    prefix="/api/clientes", tags=["Clientes"], dependencies=[Depends(autenticar_ventas)]
)
DB = Annotated[Session, Depends(get_db)]
NO_ENCONTRADO = {404: {"description": "Cliente no encontrado"}}
IDENTIFICACION_DUPLICADA = {409: {"description": "Identificación ya registrada"}}


def escribir(db: Session, operacion):
    try:
        resultado = operacion(ClienteServicio(ClienteRepositorio(db)))
        db.commit()
        if isinstance(resultado, ClienteModel):
            db.refresh(resultado)
        return resultado
    except IntegrityError as error:
        db.rollback()
        raise ErrorCliente("Identificación ya registrada", 409) from error
    except Exception:
        db.rollback()
        raise


@router.post(
    "",
    response_model=ClienteSalida,
    status_code=201,
    responses=IDENTIFICACION_DUPLICADA,
)
def registrar_cliente(entrada: ClienteEntrada, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.registrar(entrada.valores(), usuario.id))


@router.get("", response_model=list[ClienteSalida])
def listar_clientes(
    db: DB,
    usuario=Depends(autenticar_ventas),
    activo: bool | None = None,
    identificacion: str | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    return escribir(db, lambda servicio: servicio.listar(
        usuario.id,
        activo=activo,
        limite=limite,
        desplazamiento=desplazamiento,
        identificacion=identificacion,
    ))


@router.get("/{cliente_id}", response_model=ClienteSalida, responses=NO_ENCONTRADO)
def consultar_cliente(cliente_id: int, db: DB, usuario=Depends(autenticar_ventas)):
    return escribir(db, lambda servicio: servicio.consultar(cliente_id, usuario.id))


@router.put(
    "/{cliente_id}",
    response_model=ClienteSalida,
    responses={**NO_ENCONTRADO, **IDENTIFICACION_DUPLICADA},
)
def editar_cliente(
    cliente_id: int, entrada: ClienteEntrada, db: DB, usuario=Depends(autenticar_ventas)
):
    return escribir(
        db, lambda servicio: servicio.editar(cliente_id, entrada.valores(), usuario.id)
    )


@router.patch(
    "/{cliente_id}/estado",
    response_model=ClienteSalida,
    responses=NO_ENCONTRADO,
)
def cambiar_estado_cliente(
    cliente_id: int, entrada: EstadoCliente, db: DB, usuario=Depends(autenticar_ventas)
):
    return escribir(
        db, lambda servicio: servicio.cambiar_estado(cliente_id, entrada.activo, usuario.id)
    )


@router.get(
    "/{cliente_id}/ventas", response_model=list[VentaSalida],
    responses=NO_ENCONTRADO, summary="Consultar el historial de compras",
)
def historial_cliente(
    cliente_id: int,
    db: DB,
    usuario=Depends(autenticar_ventas),
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    escribir(db, lambda servicio: servicio.consultar(cliente_id, usuario.id))
    return VentaServicio(VentaRepositorio(db)).listar(
        cliente_id=cliente_id, limite=limite, desplazamiento=desplazamiento
    )


@router.post(
    "/{cliente_id}/anonimizacion", response_model=ClienteSalida, responses=NO_ENCONTRADO,
    summary="Borrar los datos personales del cliente (administrador)",
    description="Conserva las ventas. No se puede deshacer.",
)
def anonimizar_cliente(
    cliente_id: int, db: DB, usuario=Depends(requerir_perfiles("Administrador"))
):
    return escribir(db, lambda servicio: servicio.anonimizar(cliente_id, usuario.id))

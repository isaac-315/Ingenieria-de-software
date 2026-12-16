from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.clientes.servicio import ClienteServicio
from app.domain.clientes.reglas import ErrorCliente
from app.persistence.clientes.models import ClienteModel
from app.persistence.clientes.repositorio import ClienteRepositorio
from app.persistence.database import get_db
from app.presentation.clientes.esquemas import ClienteEntrada, ClienteSalida, EstadoCliente


router = APIRouter(prefix="/api/clientes", tags=["Clientes"])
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
def registrar_cliente(entrada: ClienteEntrada, db: DB):
    return escribir(db, lambda servicio: servicio.registrar(entrada.model_dump()))


@router.get("", response_model=list[ClienteSalida])
def listar_clientes(
    db: DB,
    activo: bool | None = None,
    identificacion: str | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    servicio = ClienteServicio(ClienteRepositorio(db))
    return servicio.listar(
        activo=activo,
        limite=limite,
        desplazamiento=desplazamiento,
        identificacion=identificacion,
    )


@router.get("/{cliente_id}", response_model=ClienteSalida, responses=NO_ENCONTRADO)
def consultar_cliente(cliente_id: int, db: DB):
    return ClienteServicio(ClienteRepositorio(db)).consultar(cliente_id)


@router.put(
    "/{cliente_id}",
    response_model=ClienteSalida,
    responses={**NO_ENCONTRADO, **IDENTIFICACION_DUPLICADA},
)
def editar_cliente(cliente_id: int, entrada: ClienteEntrada, db: DB):
    return escribir(db, lambda servicio: servicio.editar(cliente_id, entrada.model_dump()))


@router.patch(
    "/{cliente_id}/estado",
    response_model=ClienteSalida,
    responses=NO_ENCONTRADO,
)
def cambiar_estado_cliente(cliente_id: int, entrada: EstadoCliente, db: DB):
    return escribir(db, lambda servicio: servicio.cambiar_estado(cliente_id, entrada.activo))

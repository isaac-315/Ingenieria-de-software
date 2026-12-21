from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.application.proveedores.servicio import ProveedorServicio
from app.domain.proveedores.proveedor import DatosProveedor
from app.persistence.database import get_db
from app.persistence.proveedores.repositorio import ProveedorRepositorio
from app.presentation.inventario.acceso import autenticar
from app.presentation.proveedores.esquemas import EstadoProveedor, ProveedorEntrada, ProveedorSalida


router = APIRouter(
    prefix="/api/proveedores", tags=["Proveedores"], dependencies=[Depends(autenticar)]
)
NO_ENCONTRADO = {404: {"description": "Proveedor no encontrado"}}
RUC_DUPLICADO = {409: {"description": "RUC ya registrado"}}


def crear_servicio(db: Annotated[Session, Depends(get_db)]) -> ProveedorServicio:
    return ProveedorServicio(ProveedorRepositorio(db))


Servicio = Annotated[ProveedorServicio, Depends(crear_servicio)]


@router.post("", response_model=ProveedorSalida, status_code=201, responses=RUC_DUPLICADO)
def registrar_proveedor(entrada: ProveedorEntrada, servicio: Servicio):
    return servicio.registrar(DatosProveedor(**entrada.model_dump()))


@router.get("", response_model=list[ProveedorSalida])
def listar_proveedores(
    servicio: Servicio,
    activo: bool | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    return servicio.listar(activo, limite, desplazamiento)


@router.get("/{proveedor_id}", response_model=ProveedorSalida, responses=NO_ENCONTRADO)
def consultar_proveedor(proveedor_id: int, servicio: Servicio):
    return servicio.consultar(proveedor_id)


@router.put(
    "/{proveedor_id}",
    response_model=ProveedorSalida,
    responses={**NO_ENCONTRADO, **RUC_DUPLICADO},
)
def editar_proveedor(proveedor_id: int, entrada: ProveedorEntrada, servicio: Servicio):
    return servicio.editar(proveedor_id, DatosProveedor(**entrada.model_dump()))


@router.patch(
    "/{proveedor_id}/estado", response_model=ProveedorSalida, responses=NO_ENCONTRADO
)
def cambiar_estado_proveedor(proveedor_id: int, entrada: EstadoProveedor, servicio: Servicio):
    return servicio.cambiar_estado(proveedor_id, entrada.activo)

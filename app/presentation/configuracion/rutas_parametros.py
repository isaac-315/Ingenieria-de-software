from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.application.configuracion.parametros import ParametroServicio
from app.domain.configuracion.reglas import ErrorConfiguracion
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio
from app.persistence.database import get_db
from app.presentation.configuracion.rutas import autenticar_admin
from app.presentation.transaccion import ejecutar


router = APIRouter(
    prefix="/api/configuracion", tags=["Configuración"], dependencies=[Depends(autenticar_admin)]
)
DB = Annotated[Session, Depends(get_db)]


class ParametroEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valor: str = Field(min_length=1, max_length=300)


class ParametroSalida(BaseModel):
    clave: str
    valor: str
    descripcion: str


class EventoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario_id: int | None
    evento: str
    entidad: str
    entidad_id: str | None
    valor_anterior: str | None
    valor_nuevo: str | None
    fecha: datetime


@router.get("/parametros", response_model=list[ParametroSalida], summary="Listar parámetros")
def listar_parametros(db: DB):
    return ParametroServicio(ConfiguracionRepositorio(db)).listar()


@router.put(
    "/parametros/{clave}", response_model=ParametroSalida, summary="Cambiar un parámetro",
    description="El valor anterior queda en la bitácora.",
    responses={404: {"description": "Parámetro no encontrado"}},
)
def actualizar_parametro(
    clave: str, entrada: ParametroEntrada, db: DB, usuario=Depends(autenticar_admin)
):
    servicio = ParametroServicio(ConfiguracionRepositorio(db))
    return ejecutar(
        db, lambda: servicio.actualizar(clave, entrada.valor, usuario.id),
        ErrorConfiguracion("Otro usuario cambió el parámetro; intente de nuevo"),
    )


@router.get(
    "/bitacora", response_model=list[EventoSalida], summary="Consultar la bitácora de auditoría",
    description="Solo lectura: los eventos no se pueden modificar ni borrar.",
)
def consultar_bitacora(
    db: DB,
    evento: str | None = None,
    usuario_id: int | None = None,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    return ConfiguracionRepositorio(db).bitacora(evento, usuario_id, limite, desplazamiento)

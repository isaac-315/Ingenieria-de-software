from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.configuracion.servicio import ConfiguracionServicio
from app.domain.configuracion.reglas import ErrorConfiguracion
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio
from app.persistence.database import get_db
from app.presentation.configuracion.esquemas import (
    ClaveEntrada, EstadoUsuario, PerfilSalida, UsuarioEdicion, UsuarioEntrada, UsuarioSalida,
)
from app.presentation.inventario.acceso import requerir_perfiles


autenticar_admin = requerir_perfiles("Administrador")
router = APIRouter(
    prefix="/api/configuracion",
    tags=["Configuración"],
    dependencies=[Depends(autenticar_admin)],
)
DB = Annotated[Session, Depends(get_db)]
NO_ENCONTRADO = {404: {"description": "Usuario o perfil no encontrado"}}
CONFLICTO = {409: {"description": "Correo ya registrado o cambio no permitido"}}


def escribir(db: Session, operacion):
    try:
        resultado = operacion(ConfiguracionServicio(ConfiguracionRepositorio(db)))
        db.commit()
        return resultado
    except IntegrityError as error:
        db.rollback()
        raise ErrorConfiguracion("Correo ya registrado") from error
    except Exception:
        db.rollback()
        raise


@router.get("/perfiles", response_model=list[PerfilSalida], summary="Listar perfiles")
def listar_perfiles(db: DB):
    return ConfiguracionServicio(ConfiguracionRepositorio(db)).listar_perfiles()


@router.post(
    "/usuarios", response_model=UsuarioSalida, status_code=201,
    responses={**NO_ENCONTRADO, **CONFLICTO}, summary="Registrar usuario",
)
def registrar_usuario(entrada: UsuarioEntrada, db: DB, solicitante=Depends(autenticar_admin)):
    return escribir(db, lambda servicio: servicio.registrar_usuario(
        **entrada.valores(), solicitante_id=solicitante.id,
    ))


@router.get("/usuarios", response_model=list[UsuarioSalida], summary="Listar usuarios")
def listar_usuarios(
    db: DB,
    activo: bool | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    servicio = ConfiguracionServicio(ConfiguracionRepositorio(db))
    return servicio.listar_usuarios(activo, limite, desplazamiento)


@router.get(
    "/usuarios/{usuario_id}", response_model=UsuarioSalida,
    responses=NO_ENCONTRADO, summary="Consultar usuario",
)
def consultar_usuario(usuario_id: int, db: DB):
    return ConfiguracionServicio(ConfiguracionRepositorio(db)).consultar_usuario(usuario_id)


@router.put(
    "/usuarios/{usuario_id}", response_model=UsuarioSalida,
    responses={**NO_ENCONTRADO, **CONFLICTO}, summary="Editar usuario",
)
def editar_usuario(
    usuario_id: int, entrada: UsuarioEdicion, db: DB, solicitante=Depends(autenticar_admin)
):
    return escribir(db, lambda servicio: servicio.editar_usuario(
        usuario_id, **entrada.model_dump(), solicitante_id=solicitante.id,
    ))


@router.patch(
    "/usuarios/{usuario_id}/estado", response_model=UsuarioSalida,
    responses={**NO_ENCONTRADO, **CONFLICTO}, summary="Activar o desactivar usuario",
)
def cambiar_estado(
    usuario_id: int, entrada: EstadoUsuario, db: DB, solicitante=Depends(autenticar_admin)
):
    return escribir(db, lambda servicio: servicio.cambiar_estado(
        usuario_id, entrada.activo, solicitante.id,
    ))


@router.put(
    "/usuarios/{usuario_id}/clave", status_code=204,
    responses=NO_ENCONTRADO, summary="Restablecer la clave de un usuario",
)
def cambiar_clave(
    usuario_id: int, entrada: ClaveEntrada, db: DB, solicitante=Depends(autenticar_admin)
):
    escribir(db, lambda servicio: servicio.cambiar_clave(
        usuario_id, entrada.clave.get_secret_value(), solicitante.id,
    ))

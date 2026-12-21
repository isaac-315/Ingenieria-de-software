from fastapi import Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.configuracion.claves import hash_clave, verificar_clave
from app.persistence.configuracion.models import UsuarioModel
from app.persistence.database import get_db


basic = HTTPBasic()


def _verificar_usuario(credenciales: HTTPBasicCredentials, db: Session) -> UsuarioModel:
    usuario = db.scalar(select(UsuarioModel).where(UsuarioModel.correo == credenciales.username))
    if not (
        usuario and usuario.activo and usuario.perfil.activo
        and verificar_clave(credenciales.password, usuario.password_hash)
    ):
        raise HTTPException(401, "Credenciales inválidas", headers={"WWW-Authenticate": "Basic"})
    return usuario


def requerir_perfiles(*perfiles: str):
    permitidos = {perfil.casefold() for perfil in perfiles}

    def dependencia(
        credenciales: HTTPBasicCredentials = Depends(basic),
        db: Session = Depends(get_db),
    ):
        usuario = _verificar_usuario(credenciales, db)
        if usuario.perfil.nombre.casefold() not in permitidos:
            raise HTTPException(403, "Acceso no autorizado")
        return usuario

    return dependencia


autenticar = requerir_perfiles("Administrador", "Encargado de bodega")
autenticar_ventas = requerir_perfiles("Administrador", "Cajero")


def es_administrador(usuario):
    return usuario.perfil.nombre.casefold() == "administrador"

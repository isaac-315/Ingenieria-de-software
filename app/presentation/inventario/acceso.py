from hashlib import scrypt
from hmac import compare_digest
from secrets import token_hex

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.configuracion.models import UsuarioModel
from app.persistence.database import get_db


basic = HTTPBasic()


def hash_clave(clave, sal=None):
    sal = sal or token_hex(16)
    resultado = scrypt(clave.encode(), salt=bytes.fromhex(sal), n=16384, r=8, p=1)
    return f"scrypt${sal}${resultado.hex()}"


def autenticar(credenciales: HTTPBasicCredentials = Depends(basic), db: Session = Depends(get_db)):
    usuario = db.scalar(select(UsuarioModel).where(UsuarioModel.correo == credenciales.username))
    valido = False
    if usuario and usuario.activo and usuario.perfil.activo:
        partes = usuario.password_hash.split("$")
        if len(partes) == 3 and partes[0] == "scrypt":
            try:
                valido = compare_digest(hash_clave(credenciales.password, partes[1]), usuario.password_hash)
            except ValueError:
                pass
    if not valido:
        raise HTTPException(401, "Credenciales inválidas", headers={"WWW-Authenticate": "Basic"})
    if usuario.perfil.nombre.casefold() not in {"administrador", "encargado de bodega"}:
        raise HTTPException(403, "Acceso no autorizado")
    return usuario


def es_administrador(usuario):
    return usuario.perfil.nombre.casefold() == "administrador"

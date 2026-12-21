"""Cifrado en reposo de datos personales (RNF-15)."""

from functools import lru_cache
from hashlib import sha256
from hmac import new as hmac

from cryptography.fernet import Fernet
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.persistence.database import settings


def _clave() -> bytes:
    return settings.CLAVE_DATOS_PERSONALES.get_secret_value().encode()


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    return Fernet(_clave())


def huella(texto: str) -> str:
    """Permite buscar y comprobar duplicados sin guardar el documento en claro."""
    return hmac(sha256(b"huella:" + _clave()).digest(), texto.encode(), sha256).hexdigest()


class TextoCifrado(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else _fernet().encrypt(value.encode()).decode()

    def process_result_value(self, value, dialect):
        return None if value is None else _fernet().decrypt(value.encode()).decode()

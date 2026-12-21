from collections.abc import Callable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def ejecutar[T](db: Session, operacion: Callable[[], T], conflicto: Exception) -> T:
    """Confirma la operación completa o la revierte. Ante un dato repetido lanza `conflicto`."""
    try:
        resultado = operacion()
        db.commit()
        return resultado
    except IntegrityError as error:
        db.rollback()
        raise conflicto from error
    except Exception:
        db.rollback()
        raise

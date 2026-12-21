from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.persistence.configuracion.models import BitacoraModel


def registrar_evento(
    db: Session, usuario_id: int | None, evento: str, entidad: str,
    entidad_id=None, anterior=None, nuevo=None,
) -> None:
    """Se guarda en la transacción del caso de uso. No incluir claves ni datos personales."""
    db.add(BitacoraModel(
        usuario_id=usuario_id, evento=evento, entidad=entidad,
        entidad_id=None if entidad_id is None else str(entidad_id),
        valor_anterior=None if anterior is None else str(anterior),
        valor_nuevo=None if nuevo is None else str(nuevo),
        fecha=datetime.now(UTC),
    ))

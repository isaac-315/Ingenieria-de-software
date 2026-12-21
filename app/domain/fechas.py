from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


ZONA_LOCAL = ZoneInfo("America/Guayaquil")


def hoy_local() -> date:
    """Día en Ecuador. En UTC, las ventas de la noche caerían en el día siguiente."""
    return datetime.now(ZONA_LOCAL).date()


def en_utc(momento: datetime) -> datetime:
    """SQLite devuelve las fechas sin zona horaria; todas se guardan en UTC."""
    return momento if momento.tzinfo else momento.replace(tzinfo=UTC)

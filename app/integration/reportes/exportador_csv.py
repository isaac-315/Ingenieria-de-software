import csv
from collections.abc import Iterable, Sequence
from io import StringIO


def _celda(valor):
    # Evita que una hoja de cálculo ejecute como fórmula un texto escrito por el usuario.
    if isinstance(valor, str) and valor.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{valor}"
    return "" if valor is None else valor


def generar_csv(encabezados: Sequence[str], filas: Iterable[Sequence]) -> bytes:
    salida = StringIO(newline="")
    escritor = csv.writer(salida)
    escritor.writerow(encabezados)
    escritor.writerows([_celda(valor) for valor in fila] for fila in filas)
    # utf-8-sig permite que Excel reconozca las tildes.
    return salida.getvalue().encode("utf-8-sig")

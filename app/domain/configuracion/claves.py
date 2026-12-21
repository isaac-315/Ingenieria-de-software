from hashlib import scrypt
from hmac import compare_digest
from secrets import token_hex


def hash_clave(clave: str, sal: str | None = None) -> str:
    sal = sal or token_hex(16)
    resultado = scrypt(clave.encode(), salt=bytes.fromhex(sal), n=16384, r=8, p=1)
    return f"scrypt${sal}${resultado.hex()}"


def verificar_clave(clave: str, almacenada: str) -> bool:
    partes = almacenada.split("$")
    if len(partes) != 3 or partes[0] != "scrypt":
        return False
    try:
        return compare_digest(hash_clave(clave, partes[1]), almacenada)
    except ValueError:
        return False

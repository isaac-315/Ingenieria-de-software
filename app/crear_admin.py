"""Crea el primer administrador: python -m app.crear_admin"""

from getpass import getpass

from pydantic import ValidationError

from app.application.configuracion.servicio import ConfiguracionServicio
from app.domain.configuracion.reglas import ErrorConfiguracion
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio
from app.persistence.database import SessionLocal
from app.presentation.configuracion.esquemas import UsuarioEntrada


def main() -> None:
    with SessionLocal() as db:
        repositorio = ConfiguracionRepositorio(db)
        perfil = repositorio.buscar_perfil_por_nombre("Administrador")
        if perfil is None:
            raise SystemExit("Falta el perfil Administrador. Ejecute antes: alembic upgrade head")
        try:
            datos = UsuarioEntrada(
                nombre=input("Nombre: "), correo=input("Correo: "),
                clave=getpass("Clave (mínimo 8 caracteres): "), perfil_id=perfil.id,
            )
            ConfiguracionServicio(repositorio).registrar_usuario(**datos.valores())
        except ValidationError as error:
            campos = ", ".join(str(e["loc"][0]) for e in error.errors())
            raise SystemExit(f"Datos inválidos: {campos}") from None
        except ErrorConfiguracion as error:
            raise SystemExit(str(error)) from None
        db.commit()
    print("Administrador creado")


if __name__ == "__main__":
    main()

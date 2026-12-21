from app.application.configuracion.bitacora import registrar_evento
from app.domain.configuracion.claves import hash_clave
from app.domain.configuracion.reglas import ErrorConfiguracion
from app.persistence.configuracion.models import PerfilModel, UsuarioModel
from app.persistence.configuracion.repositorio import ConfiguracionRepositorio


class ConfiguracionServicio:
    def __init__(self, repositorio: ConfiguracionRepositorio):
        self.repo = repositorio

    def _usuario(self, usuario_id: int, bloquear: bool = False) -> UsuarioModel:
        usuario = self.repo.buscar_usuario(usuario_id, bloquear=bloquear)
        if usuario is None:
            raise ErrorConfiguracion("Usuario no encontrado", 404)
        return usuario

    def _perfil(self, perfil_id: int) -> PerfilModel:
        perfil = self.repo.buscar_perfil(perfil_id)
        if perfil is None:
            raise ErrorConfiguracion("Perfil no encontrado", 404)
        if not perfil.activo:
            raise ErrorConfiguracion("El perfil está inactivo")
        return perfil

    def _validar_correo(self, correo: str, usuario_id: int | None = None) -> None:
        existente = self.repo.buscar_usuario_por_correo(correo)
        if existente is not None and existente.id != usuario_id:
            raise ErrorConfiguracion("Correo ya registrado")

    def listar_perfiles(self) -> list[PerfilModel]:
        return self.repo.listar_perfiles()

    def listar_usuarios(self, activo=None, limite=50, desplazamiento=0) -> list[UsuarioModel]:
        return self.repo.listar_usuarios(activo, limite, desplazamiento)

    def consultar_usuario(self, usuario_id: int) -> UsuarioModel:
        return self._usuario(usuario_id)

    def _auditar(self, solicitante_id, evento, usuario, anterior=None, nuevo=None) -> None:
        registrar_evento(self.repo.db, solicitante_id, evento, "usuario", usuario.id, anterior, nuevo)

    def registrar_usuario(
        self, nombre: str, correo: str, clave: str, perfil_id: int, solicitante_id: int | None = None
    ) -> UsuarioModel:
        self._validar_correo(correo)
        usuario = UsuarioModel(
            nombre=nombre, correo=correo, password_hash=hash_clave(clave),
            perfil=self._perfil(perfil_id), activo=True,
        )
        self.repo.guardar(usuario)
        self._auditar(solicitante_id, "usuario_registrado", usuario, nuevo=usuario.perfil.nombre)
        return usuario

    def editar_usuario(
        self, usuario_id: int, nombre: str, correo: str, perfil_id: int, solicitante_id: int
    ) -> UsuarioModel:
        usuario = self._usuario(usuario_id, bloquear=True)
        self._validar_correo(correo, usuario.id)
        if perfil_id != usuario.perfil_id:
            # Evita que el administrador pierda su propio acceso por error.
            if usuario.id == solicitante_id:
                raise ErrorConfiguracion("No puede cambiar su propio perfil")
            anterior = usuario.perfil.nombre
            usuario.perfil = self._perfil(perfil_id)
            self._auditar(
                solicitante_id, "usuario_perfil", usuario, anterior, usuario.perfil.nombre
            )
        usuario.nombre = nombre
        usuario.correo = correo
        self.repo.guardar(usuario)
        return usuario

    def cambiar_estado(self, usuario_id: int, activo: bool, solicitante_id: int) -> UsuarioModel:
        usuario = self._usuario(usuario_id, bloquear=True)
        if usuario.id == solicitante_id and not activo:
            raise ErrorConfiguracion("No puede desactivar su propio usuario")
        self._auditar(solicitante_id, "usuario_estado", usuario, usuario.activo, activo)
        usuario.activo = activo
        self.repo.guardar(usuario)
        return usuario

    def cambiar_clave(self, usuario_id: int, clave: str, solicitante_id: int) -> None:
        usuario = self._usuario(usuario_id, bloquear=True)
        usuario.password_hash = hash_clave(clave)
        self._auditar(solicitante_id, "usuario_clave", usuario)
        self.repo.guardar(usuario)

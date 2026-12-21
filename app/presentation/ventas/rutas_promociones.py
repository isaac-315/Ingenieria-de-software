from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator
from sqlalchemy.orm import Session

from app.application.ventas.promociones import PromocionServicio
from app.domain.ventas.promociones import TipoPromocion
from app.domain.ventas.reglas import ErrorVenta
from app.persistence.database import get_db
from app.persistence.ventas.promociones import PromocionRepositorio
from app.presentation.inventario.acceso import autenticar_ventas, requerir_perfiles
from app.presentation.transaccion import ejecutar


administrador = requerir_perfiles("Administrador")
router = APIRouter(prefix="/api/promociones", tags=["Promociones"])
DB = Annotated[Session, Depends(get_db)]
NO_ENCONTRADA = {404: {"description": "Promoción, producto o categoría no encontrada"}}


class PromocionEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    nombre: str = Field(min_length=1, max_length=100)
    tipo: TipoPromocion
    valor: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    fecha_inicio: date
    fecha_fin: date
    productos: list[PositiveInt] = Field(default=[], max_length=500)
    categorias: list[PositiveInt] = Field(default=[], max_length=100)

    @model_validator(mode="after")
    def validar(self):
        if self.fecha_inicio > self.fecha_fin:
            raise ValueError("La fecha inicial debe preceder a la final")
        if self.tipo == TipoPromocion.PORCENTAJE and self.valor > 100:
            raise ValueError("El porcentaje no puede superar 100")
        if not self.productos and not self.categorias:
            raise ValueError("Indique al menos un producto o una categoría")
        return self


class EstadoPromocion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activa: bool


class Referencia(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int


class PromocionSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    tipo: TipoPromocion
    valor: Decimal
    fecha_inicio: date
    fecha_fin: date
    activa: bool
    productos: list[Referencia]
    categorias: list[Referencia]


def escribir(db: Session, operacion):
    servicio = PromocionServicio(PromocionRepositorio(db))
    return ejecutar(db, lambda: operacion(servicio), ErrorVenta("La promoción no es válida"))


@router.post(
    "", response_model=PromocionSalida, status_code=201, responses=NO_ENCONTRADA,
    summary="Crear promoción",
    description="El porcentaje se aplica a la línea y el monto fijo a cada unidad. Si coinciden "
                "varias promociones, se usa la de mayor descuento.",
)
def crear_promocion(entrada: PromocionEntrada, db: DB, usuario=Depends(administrador)):
    return escribir(db, lambda s: s.crear(entrada.model_dump(), usuario.id))


@router.get(
    "", response_model=list[PromocionSalida], summary="Listar promociones",
    dependencies=[Depends(autenticar_ventas)],
)
def listar_promociones(db: DB, vigentes: bool = False):
    return PromocionServicio(PromocionRepositorio(db)).listar(vigentes)


@router.patch(
    "/{promocion_id}/estado", response_model=PromocionSalida, responses=NO_ENCONTRADA,
    summary="Activar o desactivar promoción",
)
def cambiar_estado(
    promocion_id: int, entrada: EstadoPromocion, db: DB, usuario=Depends(administrador)
):
    return escribir(db, lambda s: s.cambiar_estado(promocion_id, entrada.activa, usuario.id))

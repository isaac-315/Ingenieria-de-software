from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, PositiveInt
from sqlalchemy.orm import Session

from app.application.inventario.catalogo import CatalogoServicio
from app.domain.inventario.reglas import ErrorInventario
from app.persistence.database import get_db
from app.persistence.inventario.catalogo import CatalogoRepositorio
from app.presentation.inventario.acceso import autenticar
from app.presentation.inventario.esquemas import TarifaIva, Texto
from app.presentation.transaccion import ejecutar


router = APIRouter(prefix="/api/inventario", tags=["Catálogo"], dependencies=[Depends(autenticar)])
DB = Annotated[Session, Depends(get_db)]
NO_ENCONTRADO = {404: {"description": "Producto, categoría o proveedor no encontrado"}}
REPETIDA = {409: {"description": "La categoría ya existe"}}


class CategoriaEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    nombre: str = Field(min_length=1, max_length=80)
    descripcion: str = Field(default="", max_length=200)


class CategoriaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    descripcion: str


class ProductoEdicion(BaseModel):
    """El precio y el stock tienen sus propias operaciones porque dejan historial."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    descripcion: Texto
    unidad: str = Field(min_length=1, max_length=30)
    minimo: Decimal = Field(ge=0, max_digits=15, decimal_places=3)
    tarifa_iva: TarifaIva
    categoria_id: PositiveInt | None = None
    proveedor_id: PositiveInt | None = None


class EstadoProducto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activo: bool


class ProductoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    codigo_barras: str
    descripcion: str
    unidad: str
    precio: Decimal
    tarifa_iva: Decimal
    stock: Decimal
    minimo: Decimal
    perecible: bool
    activo: bool
    categoria_id: int | None
    proveedor_id: int | None


def escribir(db: Session, operacion):
    servicio = CatalogoServicio(CatalogoRepositorio(db))
    return ejecutar(db, lambda: operacion(servicio), ErrorInventario("La categoría ya existe"))


@router.post(
    "/categorias", response_model=CategoriaSalida, status_code=201,
    responses=REPETIDA, summary="Crear categoría",
)
def crear_categoria(entrada: CategoriaEntrada, db: DB):
    return escribir(db, lambda s: s.crear_categoria(entrada.nombre, entrada.descripcion))


@router.get("/categorias", response_model=list[CategoriaSalida], summary="Listar categorías")
def listar_categorias(db: DB):
    return CatalogoRepositorio(db).categorias()


@router.put(
    "/categorias/{categoria_id}", response_model=CategoriaSalida,
    responses={**NO_ENCONTRADO, **REPETIDA}, summary="Editar categoría",
)
def editar_categoria(categoria_id: int, entrada: CategoriaEntrada, db: DB):
    return escribir(
        db, lambda s: s.editar_categoria(categoria_id, entrada.nombre, entrada.descripcion)
    )


@router.get("/productos", response_model=list[ProductoSalida], summary="Buscar productos")
def listar_productos(
    db: DB,
    texto: Annotated[str | None, Query(max_length=100)] = None,
    categoria_id: int | None = None,
    activo: bool | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
):
    return CatalogoRepositorio(db).productos(texto, categoria_id, activo, limite, desplazamiento)


@router.put(
    "/productos/{producto_id}", response_model=ProductoSalida,
    responses=NO_ENCONTRADO, summary="Editar producto",
)
def editar_producto(producto_id: int, entrada: ProductoEdicion, db: DB, usuario=Depends(autenticar)):
    return escribir(db, lambda s: s.editar_producto(producto_id, entrada.model_dump(), usuario.id))


@router.patch(
    "/productos/{producto_id}/estado", response_model=ProductoSalida,
    responses=NO_ENCONTRADO, summary="Activar o inactivar producto",
)
def cambiar_estado(producto_id: int, entrada: EstadoProducto, db: DB, usuario=Depends(autenticar)):
    return escribir(db, lambda s: s.cambiar_estado(producto_id, entrada.activo, usuario.id))

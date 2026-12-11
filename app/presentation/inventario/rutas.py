from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.inventario.servicio import InventarioServicio
from app.domain.inventario.reglas import ErrorInventario
from app.integration.inventario.etiquetas import generar_etiquetas
from app.persistence.database import get_db, settings
from app.persistence.inventario.models import Lote, Movimiento, Precio, Producto
from app.persistence.inventario.repositorio import InventarioRepositorio
from app.presentation.inventario.acceso import autenticar, es_administrador
from app.presentation.inventario.esquemas import (
    AjusteEntrada, PrecioEntrada, ProductoEntrada, RecepcionEntrada,
)


router = APIRouter(prefix="/api/inventario", tags=["Inventario"], dependencies=[Depends(autenticar)])
DB = Annotated[Session, Depends(get_db)]


def escribir(db, operacion):
    try:
        resultado = operacion(InventarioServicio(InventarioRepositorio(db)))
        db.commit()
        if isinstance(resultado, (Producto, Movimiento)):
            db.refresh(resultado)
        return resultado
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "El código o referencia ya existe o la relación no es válida") from error
    except Exception:
        db.rollback()
        raise


@router.post("/productos", status_code=201)
def crear_producto(entrada: ProductoEntrada, db: DB):
    return escribir(db, lambda servicio: servicio.crear_producto(entrada.model_dump()))


@router.get("/stock")
def consultar_stock(db: DB, bajo_minimo: bool = False):
    consulta = select(Producto).order_by(Producto.id)
    if bajo_minimo:
        consulta = consulta.where(Producto.stock <= Producto.minimo)
    return list(db.scalars(consulta))


@router.get("/kardex")
def kardex(db: DB, producto_id: int | None = None, limite: Annotated[int, Query(ge=1, le=200)] = 50,
           desplazamiento: Annotated[int, Query(ge=0)] = 0):
    consulta = select(Movimiento).order_by(Movimiento.id.desc())
    if producto_id is not None:
        consulta = consulta.where(Movimiento.producto_id == producto_id)
    return list(db.scalars(consulta.offset(desplazamiento).limit(limite)))


@router.post("/productos/{producto_id}/ajustes", status_code=201)
def ajustar(producto_id: int, entrada: AjusteEntrada, db: DB, usuario=Depends(autenticar)):
    if not entrada.cantidad:
        raise ErrorInventario("La cantidad debe ser distinta de cero", 422)
    return escribir(db, lambda servicio: servicio.ajustar(
        producto_id, entrada.cantidad, entrada.motivo, entrada.documento,
        usuario.id, es_administrador(usuario),
    ))


@router.post("/recepciones", status_code=201)
def recibir(entrada: RecepcionEntrada, db: DB, usuario=Depends(autenticar)):
    return escribir(db, lambda servicio: servicio.recibir(entrada, usuario.id))


@router.get("/caducidades")
def caducidades(db: DB, dias: Annotated[int, Query(ge=0, le=365)] | None = None):
    plazo = settings.INVENTARIO_DIAS_ALERTA_CADUCIDAD if dias is None else dias
    limite = datetime.now(UTC).date() + timedelta(days=plazo)
    return list(db.scalars(select(Lote).where(Lote.caducidad <= limite).order_by(Lote.caducidad)))


@router.patch("/productos/{producto_id}/precio")
def cambiar_precio(producto_id: int, entrada: PrecioEntrada, db: DB, usuario=Depends(autenticar)):
    return escribir(db, lambda servicio: servicio.precio(producto_id, entrada.precio, usuario.id))


@router.get("/etiquetas", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def etiquetas(db: DB, productos: Annotated[list[int] | None, Query()] = None,
              fecha_cambio: date | None = None,
              ancho: Annotated[int, Query(ge=30, le=150)] = 50,
              alto: Annotated[int, Query(ge=20, le=100)] = 30):
    if bool(productos) == bool(fecha_cambio):
        raise ErrorInventario("Selecciona productos o una fecha de cambio de precio", 422)
    if productos:
        ids = productos
    else:
        ids = select(Precio.producto_id).where(Precio.fecha == fecha_cambio)
    seleccion = list(db.scalars(select(Producto).where(Producto.id.in_(ids)).order_by(Producto.id)))
    if not seleccion:
        raise ErrorInventario("No hay productos para etiquetar", 404)
    return Response(generar_etiquetas(seleccion, ancho, alto), media_type="application/pdf")

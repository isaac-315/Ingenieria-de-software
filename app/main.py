
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.persistence.database import engine
from app.domain.proveedores.proveedor import ProveedorNoEncontrado, RucDuplicado
from app.presentation.proveedores.rutas import router as proveedores_router


app = FastAPI(
    title="SIGEM API",
    description="Sistema de Gestión de Minimercado",
    version="1.0.0"
)


app.include_router(proveedores_router)


@app.exception_handler(ProveedorNoEncontrado)
def proveedor_no_encontrado(request: Request, error: ProveedorNoEncontrado):
    return JSONResponse(status_code=404, content={"detail": "Proveedor no encontrado"})


@app.exception_handler(RucDuplicado)
def ruc_duplicado(request: Request, error: RucDuplicado):
    return JSONResponse(status_code=409, content={"detail": "RUC ya registrado"})


@app.get("/")
def inicio():
    return {
        "mensaje": "Bienvenido a SIGEM",
        "estado": "API funcionando"
    }


@app.get("/db")
def verificar_base_datos():
    with engine.connect() as conexion:
        resultado = conexion.execute(
            text("SELECT current_database(), current_user")
        ).fetchone()

    return {
        "estado": "Conectado correctamente",
        "base_datos": resultado[0],
        "usuario": resultado[1]
    }

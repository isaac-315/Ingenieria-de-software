
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.persistence.database import engine
from app.domain.proveedores.proveedor import ProveedorNoEncontrado, RucDuplicado
from app.domain.proveedores.pedido import ConflictoPedido, PedidoNoEncontrado
from app.presentation.proveedores.rutas import router as proveedores_router
from app.presentation.proveedores.rutas_pedidos import router as pedidos_router
from app.domain.inventario.reglas import ErrorInventario
from app.presentation.inventario.rutas import router as inventario_router
from app.domain.clientes.reglas import ErrorCliente
from app.presentation.clientes.rutas import router as clientes_router
from app.domain.ventas.reglas import ErrorVenta
from app.presentation.ventas.rutas import router as ventas_router
from app.domain.caja.reglas import ErrorCaja
from app.presentation.caja.rutas import router as caja_router
from app.domain.configuracion.reglas import ErrorConfiguracion
from app.presentation.configuracion.rutas import router as configuracion_router
from app.domain.reportes.reglas import ErrorReporte
from app.presentation.reportes.rutas import router as reportes_router
from app.presentation.configuracion.rutas_parametros import router as parametros_router
from app.presentation.inventario.rutas_catalogo import router as catalogo_router
from app.presentation.ventas.rutas_facturacion import router as facturacion_router
from app.presentation.ventas.rutas_promociones import router as promociones_router


app = FastAPI(
    title="SIGEM API",
    description="Sistema de Gestión de Minimercado",
    version="1.0.0"
)


app.include_router(proveedores_router)
app.include_router(pedidos_router)
app.include_router(inventario_router)
app.include_router(clientes_router)
app.include_router(ventas_router)
app.include_router(caja_router)
app.include_router(configuracion_router)
app.include_router(reportes_router)
app.include_router(parametros_router)
app.include_router(catalogo_router)
app.include_router(promociones_router)
app.include_router(facturacion_router)


@app.exception_handler(ErrorCaja)
@app.exception_handler(ErrorConfiguracion)
@app.exception_handler(ErrorReporte)
def error_de_negocio(request: Request, error: ErrorCaja | ErrorConfiguracion | ErrorReporte):
    return JSONResponse(status_code=error.estado, content={"detail": str(error)})


@app.exception_handler(ErrorCliente)
def error_cliente(request: Request, error: ErrorCliente):
    return JSONResponse(status_code=error.estado, content={"detail": str(error)})


@app.exception_handler(ErrorVenta)
def error_venta(request: Request, error: ErrorVenta):
    return JSONResponse(status_code=error.estado, content={"detail": str(error)})


@app.exception_handler(ErrorInventario)
def error_inventario(request: Request, error: ErrorInventario):
    return JSONResponse(status_code=error.estado, content={"detail": str(error)})


@app.exception_handler(PedidoNoEncontrado)
def pedido_no_encontrado(request: Request, error: PedidoNoEncontrado):
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(ConflictoPedido)
def conflicto_pedido(request: Request, error: ConflictoPedido):
    return JSONResponse(status_code=409, content={"detail": str(error)})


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

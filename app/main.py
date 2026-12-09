
from fastapi import FastAPI
from sqlalchemy import text
from app.persistence.database import engine


app = FastAPI(
    title="SIGEM API",
    description="Sistema de Gestión de Minimercado",
    version="1.0.0"
)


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

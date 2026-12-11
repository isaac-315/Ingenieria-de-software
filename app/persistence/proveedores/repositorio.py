from dataclasses import fields

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.proveedores.proveedor import CondicionPago, Proveedor, RucDuplicado
from app.persistence.proveedores.models import ProveedorModel


class ProveedorRepositorio:
    def __init__(self, db: Session):
        self.db = db

    def buscar(self, proveedor_id: int):
        return self.db.get(ProveedorModel, proveedor_id)

    def listar(self, activo: bool | None, limite: int, desplazamiento: int):
        consulta = select(ProveedorModel).order_by(ProveedorModel.id)
        if activo is not None:
            consulta = consulta.where(ProveedorModel.activo == activo)
        registros = self.db.scalars(consulta.offset(desplazamiento).limit(limite))
        return [self.a_dominio(registro) for registro in registros]

    def guardar(self, registro: ProveedorModel):
        self.db.add(registro)
        try:
            self.db.flush()
            proveedor = self.a_dominio(registro)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if restriccion == "uq_proveedores_ruc" or str(error.orig) == (
                "UNIQUE constraint failed: proveedores.ruc"
            ):
                raise RucDuplicado from error
            raise
        return proveedor

    @staticmethod
    def a_dominio(registro: ProveedorModel):
        datos = {campo.name: getattr(registro, campo.name) for campo in fields(Proveedor)}
        datos["condicion_pago"] = CondicionPago(datos["condicion_pago"])
        return Proveedor(**datos)

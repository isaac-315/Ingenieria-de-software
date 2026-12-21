"""Agregar catálogo, promociones, pagos, facturación, parámetros, bitácora y cifrado de clientes.

Necesita CLAVE_DATOS_PERSONALES porque cifra los clientes que ya existen.
"""

from alembic import context, op
import sqlalchemy as sa

from app.persistence.cifrado import TextoCifrado, huella

revision = "e9c1a7d4b853"
down_revision = "d7b3e5f10a42"
branch_labels = None
depends_on = None

DATOS_CLIENTE = {
    "identificacion": 13, "nombres": 150, "correo": 150, "telefono": 30, "direccion": 250,
}


def _exigir_conexion():
    if context.is_offline_mode():
        raise RuntimeError(
            "Esta migración cifra datos existentes: ejecútela con conexión, sin --sql"
        )


def _crear_configuracion():
    op.create_table(
        "parametros",
        sa.Column("clave", sa.String(50), primary_key=True),
        sa.Column("valor", sa.String(300), nullable=False),
        sa.Column("actualizado", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    )
    op.create_table(
        "bitacora",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("evento", sa.String(60), nullable=False),
        sa.Column("entidad", sa.String(40), nullable=False),
        sa.Column("entidad_id", sa.String(50), nullable=True),
        sa.Column("valor_anterior", sa.Text(), nullable=True),
        sa.Column("valor_nuevo", sa.Text(), nullable=True),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
    )
    for columna in ("usuario_id", "evento", "fecha"):
        op.create_index(f"ix_bitacora_{columna}", "bitacora", [columna])
    # La base también impide modificar la bitácora, aunque no se use la API.
    op.execute(
        "CREATE FUNCTION bitacora_inmutable() RETURNS trigger LANGUAGE plpgsql AS $$ "
        "BEGIN RAISE EXCEPTION 'La bitácora no se puede modificar ni borrar'; END $$"
    )
    op.execute(
        "CREATE TRIGGER bitacora_solo_insercion BEFORE UPDATE OR DELETE OR TRUNCATE ON bitacora "
        "FOR EACH STATEMENT EXECUTE FUNCTION bitacora_inmutable()"
    )


def _crear_catalogo():
    op.create_table(
        "categorias",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(80), nullable=False, unique=True),
        sa.Column("descripcion", sa.String(200), nullable=False),
    )
    op.add_column(
        "productos", sa.Column("tarifa_iva", sa.Numeric(5, 2), nullable=False, server_default="15")
    )
    op.add_column(
        "productos", sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true())
    )
    for columna, tabla in (("categoria_id", "categorias"), ("proveedor_id", "proveedores")):
        op.add_column("productos", sa.Column(columna, sa.Integer(), nullable=True))
        op.create_foreign_key(f"fk_productos_{columna}", "productos", tabla, [columna], ["id"])
        op.create_index(f"ix_productos_{columna}", "productos", [columna])


def _crear_promociones():
    op.create_table(
        "promociones",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("valor", sa.Numeric(12, 2), nullable=False),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column("fecha_fin", sa.Date(), nullable=False),
        sa.Column("activa", sa.Boolean(), nullable=False),
        sa.CheckConstraint("fecha_inicio <= fecha_fin", name="ck_promociones_vigencia"),
        sa.CheckConstraint(
            "valor > 0 AND (tipo = 'monto_fijo' OR (tipo = 'porcentaje' AND valor <= 100))",
            name="ck_promociones_valor",
        ),
    )
    for nombre, tabla in (("producto", "productos"), ("categoria", "categorias")):
        op.create_table(
            f"promocion_{nombre}",
            sa.Column(
                "promocion_id", sa.Integer(), sa.ForeignKey("promociones.id"), primary_key=True
            ),
            sa.Column(
                f"{nombre}_id", sa.Integer(), sa.ForeignKey(f"{tabla}.id"), primary_key=True
            ),
        )


def _ampliar_ventas():
    op.add_column(
        "ventas", sa.Column("descuento", sa.Numeric(14, 2), nullable=False, server_default="0")
    )
    op.drop_constraint("ck_ventas_estado", "ventas", type_="check")
    op.create_check_constraint(
        "ck_ventas_estado", "ventas",
        "estado IN ('en_espera', 'completada', 'cancelada', 'anulada')",
    )
    op.add_column(
        "detalles_venta",
        sa.Column("descuento", sa.Numeric(14, 2), nullable=False, server_default="0"),
    )
    op.add_column(
        "detalles_venta",
        sa.Column("tarifa_iva", sa.Numeric(5, 2), nullable=False, server_default="15"),
    )
    op.create_table(
        "pagos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("venta_id", sa.Integer(), sa.ForeignKey("ventas.id"), nullable=False),
        sa.Column("metodo", sa.String(20), nullable=False),
        sa.Column("valor", sa.Numeric(14, 2), nullable=False),
        sa.Column("vuelto", sa.Numeric(14, 2), nullable=False),
        sa.Column("ultimos_digitos", sa.String(4), nullable=True),
        sa.Column("referencia", sa.String(100), nullable=True),
        sa.Column("numero_aprobacion", sa.String(12), nullable=True),
        sa.CheckConstraint("valor >= 0 AND vuelto >= 0", name="ck_pagos_valor"),
        sa.CheckConstraint(
            "metodo IN ('efectivo', 'tarjeta', 'transferencia')", name="ck_pagos_metodo"
        ),
    )
    op.create_index("ix_pagos_venta_id", "pagos", ["venta_id"])
    # Las ventas anteriores tenían un solo método. Si no se reconoce, se conserva como referencia.
    op.execute(
        "INSERT INTO pagos (venta_id, metodo, valor, vuelto, referencia) "
        "SELECT id, CASE WHEN lower(metodo_pago) IN ('tarjeta', 'transferencia') "
        "THEN lower(metodo_pago) ELSE 'efectivo' END, total, 0, "
        "CASE WHEN lower(metodo_pago) NOT IN ('efectivo', 'tarjeta', 'transferencia') "
        "THEN metodo_pago END FROM ventas"
    )


def _crear_facturacion():
    op.create_table(
        "comprobantes_electronicos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("venta_id", sa.Integer(), sa.ForeignKey("ventas.id"), nullable=True, unique=True),
        sa.Column(
            "origen_id", sa.Integer(), sa.ForeignKey("comprobantes_electronicos.id"),
            nullable=True, unique=True,
        ),
        sa.Column("numeracion", sa.String(17), nullable=False),
        sa.Column("clave_acceso", sa.String(49), nullable=False, unique=True),
        sa.Column("xml", sa.Text(), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("fecha_emision", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fecha_autorizacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("numero_autorizacion", sa.String(49), nullable=True),
        sa.Column("mensaje", sa.String(300), nullable=True),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'autorizado', 'no_autorizado')", name="ck_comprobantes_estado"
        ),
        sa.CheckConstraint(
            "(tipo = 'factura' AND venta_id IS NOT NULL AND origen_id IS NULL) OR "
            "(tipo = 'nota_credito' AND venta_id IS NULL AND origen_id IS NOT NULL)",
            name="ck_comprobantes_origen",
        ),
    )
    op.create_index(
        "ix_comprobantes_electronicos_estado", "comprobantes_electronicos", ["estado"]
    )
    op.create_table(
        "outbox",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "comprobante_id", sa.Integer(), sa.ForeignKey("comprobantes_electronicos.id"),
            nullable=False, unique=True,
        ),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("creado", sa.DateTime(timezone=True), nullable=False),
        sa.Column("intentos", sa.Integer(), nullable=False),
        sa.Column("proximo_intento", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_outbox_proximo_intento", "outbox", ["proximo_intento"])
    op.create_table(
        "secuencias_comprobante",
        sa.Column("serie", sa.String(30), primary_key=True),
        sa.Column("ultimo", sa.Integer(), nullable=False),
    )


def _tabla_clientes(tipo) -> sa.TableClause:
    return sa.table(
        "clientes", sa.column("id", sa.Integer), sa.column("tipo_documento", sa.String),
        sa.column("documento_huella", sa.String),
        *(sa.column(nombre, tipo) for nombre in DATOS_CLIENTE),
    )


def _convertir_clientes(origen, destino, calculadas):
    """Vuelve a escribir los datos personales de cada cliente con otro tipo de columna."""
    conexion = op.get_bind()
    lectura, escritura = _tabla_clientes(origen), _tabla_clientes(destino)
    consulta = sa.select(lectura.c.id, *(lectura.c[nombre] for nombre in DATOS_CLIENTE))
    for cliente in conexion.execute(consulta).mappings().all():
        valores = {nombre: cliente[nombre] for nombre in DATOS_CLIENTE}
        conexion.execute(
            sa.update(escritura).where(escritura.c.id == cliente["id"])
            .values(**valores, **calculadas(cliente["identificacion"]))
        )


def _cifrar_clientes():
    op.drop_constraint("uq_clientes_identificacion", "clientes", type_="unique")
    op.drop_constraint("ck_clientes_identificacion_longitud", "clientes", type_="check")
    for nombre in DATOS_CLIENTE:
        op.alter_column("clientes", nombre, type_=sa.Text(), existing_nullable=False)
    op.add_column("clientes", sa.Column("tipo_documento", sa.String(20), nullable=True))
    op.add_column("clientes", sa.Column("documento_huella", sa.String(64), nullable=True))
    op.add_column("clientes", sa.Column("fecha_nacimiento", sa.Text(), nullable=True))
    op.add_column(
        "clientes", sa.Column("fecha_consentimiento", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("clientes", sa.Column("usuario_consentimiento_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_clientes_usuario_consentimiento_id", "clientes", "usuarios",
        ["usuario_consentimiento_id"], ["id"],
    )
    op.add_column(
        "clientes",
        sa.Column("anonimizado", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    _convertir_clientes(sa.Text(), TextoCifrado(), lambda identificacion: {
        "tipo_documento": "ruc" if len(identificacion) == 13 else "cedula",
        "documento_huella": huella(identificacion),
    })
    op.alter_column("clientes", "tipo_documento", nullable=False)
    op.alter_column("clientes", "documento_huella", nullable=False)
    op.create_unique_constraint(
        "uq_clientes_documento", "clientes", ["tipo_documento", "documento_huella"]
    )
    op.create_index("ix_clientes_documento_huella", "clientes", ["documento_huella"])


def upgrade():
    _exigir_conexion()
    _crear_configuracion()
    _crear_catalogo()
    _crear_promociones()
    _ampliar_ventas()
    _crear_facturacion()
    _cifrar_clientes()


def downgrade():
    """Falla sin cambiar nada si hay ventas en espera o canceladas, pasaportes o anonimizados."""
    _exigir_conexion()
    op.drop_index("ix_clientes_documento_huella", table_name="clientes")
    op.drop_constraint("uq_clientes_documento", "clientes", type_="unique")
    _convertir_clientes(TextoCifrado(), sa.Text(), lambda _: {})
    op.drop_constraint("fk_clientes_usuario_consentimiento_id", "clientes", type_="foreignkey")
    for columna in (
        "tipo_documento", "documento_huella", "fecha_nacimiento", "fecha_consentimiento",
        "usuario_consentimiento_id", "anonimizado",
    ):
        op.drop_column("clientes", columna)
    for nombre, longitud in DATOS_CLIENTE.items():
        op.alter_column("clientes", nombre, type_=sa.String(longitud), existing_nullable=False)
    op.create_unique_constraint("uq_clientes_identificacion", "clientes", ["identificacion"])
    op.create_check_constraint(
        "ck_clientes_identificacion_longitud", "clientes", "length(identificacion) IN (10, 13)"
    )

    for tabla in ("secuencias_comprobante", "outbox", "comprobantes_electronicos", "pagos"):
        op.drop_table(tabla)
    op.drop_column("detalles_venta", "tarifa_iva")
    op.drop_column("detalles_venta", "descuento")
    op.drop_constraint("ck_ventas_estado", "ventas", type_="check")
    op.create_check_constraint(
        "ck_ventas_estado", "ventas", "estado IN ('completada', 'anulada')"
    )
    op.drop_column("ventas", "descuento")

    for tabla in ("promocion_categoria", "promocion_producto", "promociones"):
        op.drop_table(tabla)
    for columna in ("proveedor_id", "categoria_id"):
        op.drop_index(f"ix_productos_{columna}", table_name="productos")
        op.drop_constraint(f"fk_productos_{columna}", "productos", type_="foreignkey")
        op.drop_column("productos", columna)
    op.drop_column("productos", "activo")
    op.drop_column("productos", "tarifa_iva")
    op.drop_table("categorias")
    op.drop_table("bitacora")
    op.execute("DROP FUNCTION bitacora_inmutable()")
    op.drop_table("parametros")

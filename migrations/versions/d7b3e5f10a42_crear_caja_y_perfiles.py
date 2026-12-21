"""Crear tablas de caja, asociar ventas a sesiones y registrar los perfiles base."""

from alembic import op
import sqlalchemy as sa

revision = "d7b3e5f10a42"
down_revision = "c4f8a21d9e30"
branch_labels = None
depends_on = None

PERFILES = (
    ("Administrador", "Acceso completo al sistema"),
    ("Encargado de bodega", "Gestión de proveedores e inventario"),
    ("Cajero", "Registro de ventas y manejo de caja"),
)


def upgrade():
    op.create_table(
        "sesiones_caja",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("fondo_inicial", sa.Numeric(14, 2), nullable=False),
        sa.Column("estado", sa.String(25), nullable=False),
        sa.Column("apertura", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("fondo_inicial >= 0", name="ck_sesiones_caja_fondo"),
        sa.CheckConstraint(
            "estado IN ('abierta', 'en_arqueo', 'pendiente_autorizacion', 'cerrada')",
            name="ck_sesiones_caja_estado",
        ),
    )
    op.create_index(
        "uq_sesiones_caja_usuario_en_uso", "sesiones_caja", ["usuario_id"], unique=True,
        postgresql_where=sa.text("estado IN ('abierta', 'en_arqueo')"),
    )
    op.create_table(
        "movimientos_caja",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sesion_id", sa.Integer(), sa.ForeignKey("sesiones_caja.id"), nullable=False),
        sa.Column("venta_id", sa.Integer(), sa.ForeignKey("ventas.id"), nullable=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("metodo_pago", sa.String(30), nullable=False),
        sa.Column("monto", sa.Numeric(14, 2), nullable=False),
        sa.Column("motivo", sa.String(250), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("monto >= 0", name="ck_movimientos_caja_monto"),
        sa.CheckConstraint(
            "tipo IN ('venta', 'anulacion', 'ingreso', 'egreso')", name="ck_movimientos_caja_tipo"
        ),
    )
    op.create_index("ix_movimientos_caja_sesion_id", "movimientos_caja", ["sesion_id"])
    op.create_index("ix_movimientos_caja_venta_id", "movimientos_caja", ["venta_id"])
    op.create_table(
        "cierres_caja",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "sesion_id", sa.Integer(), sa.ForeignKey("sesiones_caja.id"), nullable=False, unique=True
        ),
        sa.Column("efectivo_esperado", sa.Numeric(14, 2), nullable=False),
        sa.Column("efectivo_contado", sa.Numeric(14, 2), nullable=False),
        sa.Column("diferencia", sa.Numeric(14, 2), nullable=False),
        sa.Column("conteo", sa.JSON(), nullable=False),
        sa.Column("observacion", sa.String(250), nullable=True),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("autorizador_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("autorizacion", sa.DateTime(timezone=True), nullable=True),
    )
    # Admite nulos porque las ventas anteriores a este módulo no tienen sesión.
    op.add_column("ventas", sa.Column("sesion_caja_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_ventas_sesion_caja_id", "ventas", "sesiones_caja", ["sesion_caja_id"], ["id"]
    )
    op.create_index("ix_ventas_sesion_caja_id", "ventas", ["sesion_caja_id"])

    # Respeta los perfiles que ya se hayan creado a mano.
    for nombre, descripcion in PERFILES:
        op.execute(
            sa.text(
                "INSERT INTO perfiles (nombre, descripcion, activo) "
                "SELECT :nombre, :descripcion, true WHERE NOT EXISTS "
                "(SELECT 1 FROM perfiles WHERE lower(nombre) = lower(:nombre))"
            ).bindparams(
                sa.bindparam("nombre", nombre, sa.String),
                sa.bindparam("descripcion", descripcion, sa.String),
            )
        )


def downgrade():
    # Los perfiles se conservan porque puede haber usuarios que los utilicen.
    op.drop_table("cierres_caja")
    op.drop_table("movimientos_caja")
    op.drop_index("ix_ventas_sesion_caja_id", table_name="ventas")
    op.drop_constraint("fk_ventas_sesion_caja_id", "ventas", type_="foreignkey")
    op.drop_column("ventas", "sesion_caja_id")
    op.drop_table("sesiones_caja")

"""Crear tablas de clientes, ventas y detalles de venta."""

from alembic import op
import sqlalchemy as sa

revision = "c4f8a21d9e30"
down_revision = "be170efc3110"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "clientes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("identificacion", sa.String(13), nullable=False),
        sa.Column("nombres", sa.String(150), nullable=False),
        sa.Column("correo", sa.String(150), nullable=False),
        sa.Column("telefono", sa.String(30), nullable=False),
        sa.Column("direccion", sa.String(250), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("identificacion", name="uq_clientes_identificacion"),
        sa.CheckConstraint(
            "length(identificacion) IN (10, 13)",
            name="ck_clientes_identificacion_longitud",
        ),
    )
    op.create_table(
        "ventas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("numero_comprobante", sa.String(40), nullable=False),
        sa.Column("cliente_id", sa.Integer(), sa.ForeignKey("clientes.id"), nullable=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False),
        sa.Column("iva", sa.Numeric(14, 2), nullable=False),
        sa.Column("total", sa.Numeric(14, 2), nullable=False),
        sa.Column("metodo_pago", sa.String(30), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.UniqueConstraint("numero_comprobante", name="uq_ventas_numero_comprobante"),
        sa.CheckConstraint("subtotal >= 0 AND iva >= 0 AND total >= 0", name="ck_ventas_totales"),
        sa.CheckConstraint("estado IN ('completada', 'anulada')", name="ck_ventas_estado"),
    )
    op.create_index("ix_ventas_cliente_id", "ventas", ["cliente_id"])
    op.create_index("ix_ventas_usuario_id", "ventas", ["usuario_id"])
    op.create_table(
        "detalles_venta",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("venta_id", sa.Integer(), sa.ForeignKey("ventas.id"), nullable=False),
        sa.Column("producto_id", sa.Integer(), sa.ForeignKey("productos.id"), nullable=False),
        sa.Column("cantidad", sa.Numeric(15, 3), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(14, 2), nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False),
        sa.CheckConstraint(
            "cantidad > 0 AND precio_unitario >= 0 AND subtotal >= 0",
            name="ck_detalles_venta_importes",
        ),
    )
    op.create_index("ix_detalles_venta_venta_id", "detalles_venta", ["venta_id"])
    op.create_index("ix_detalles_venta_producto_id", "detalles_venta", ["producto_id"])


def downgrade():
    op.drop_table("detalles_venta")
    op.drop_table("ventas")
    op.drop_table("clientes")

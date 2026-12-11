"""Agregar pedidos, líneas y facturas de proveedores."""

from alembic import op
import sqlalchemy as sa

revision = "a02c681fa055"
down_revision = "3c710c765411"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "pedidos_proveedor",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("proveedor_id", sa.Integer(), sa.ForeignKey("proveedores.id"), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("estado", sa.String(24), nullable=False),
    )
    op.create_index("ix_pedidos_proveedor_proveedor_id", "pedidos_proveedor", ["proveedor_id"])
    op.create_table(
        "detalles_pedido",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("pedido_id", sa.Integer(), sa.ForeignKey("pedidos_proveedor.id"), nullable=False),
        sa.Column("producto", sa.String(100), nullable=False),
        sa.Column("cantidad", sa.Numeric(12, 3), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(12, 2), nullable=False),
        sa.Column("recibida", sa.Numeric(12, 3), nullable=False),
        sa.CheckConstraint("cantidad > 0 AND recibida >= 0 AND recibida <= cantidad AND costo_unitario >= 0", name="ck_detalles_pedido_importes"),
    )
    op.create_index("ix_detalles_pedido_pedido_id", "detalles_pedido", ["pedido_id"])
    op.create_table(
        "facturas_proveedor",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("pedido_id", sa.Integer(), sa.ForeignKey("pedidos_proveedor.id"), nullable=False),
        sa.Column("numero", sa.String(60), nullable=False),
        sa.Column("valor", sa.Numeric(14, 2), nullable=False),
        sa.Column("vencimiento", sa.Date(), nullable=False),
        sa.Column("pagada", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("pedido_id", "numero", name="uq_facturas_pedido_numero"),
        sa.CheckConstraint("valor > 0", name="ck_facturas_proveedor_valor"),
    )
    op.create_index("ix_facturas_proveedor_pedido_id", "facturas_proveedor", ["pedido_id"])


def downgrade():
    op.drop_table("facturas_proveedor")
    op.drop_table("detalles_pedido")
    op.drop_table("pedidos_proveedor")

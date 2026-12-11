"""Agregar catálogo, kardex, recepciones y alertas de inventario."""

from alembic import op
import sqlalchemy as sa

revision = "be170efc3110"
down_revision = "a02c681fa055"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "productos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("codigo", sa.String(40), unique=True, nullable=False),
        sa.Column("descripcion", sa.String(100), nullable=False),
        sa.Column("unidad", sa.String(30), nullable=False),
        sa.Column("codigo_barras", sa.String(64), unique=True, nullable=False),
        sa.Column("formato", sa.String(8), nullable=False),
        sa.Column("perecible", sa.Boolean(), nullable=False),
        sa.Column("precio", sa.Numeric(14,2), nullable=False),
        sa.Column("costo", sa.Numeric(18,6), nullable=False),
        sa.Column("stock", sa.Numeric(15,3), nullable=False),
        sa.Column("minimo", sa.Numeric(15,3), nullable=False),
    )
    op.create_table(
        "inventario_movimientos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("producto_id", sa.Integer(), sa.ForeignKey("productos.id"), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("cantidad", sa.Numeric(15,3), nullable=False),
        sa.Column("previo", sa.Numeric(15,3), nullable=False),
        sa.Column("resultante", sa.Numeric(15,3), nullable=False),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("autorizador_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=True),
        sa.Column("documento", sa.String(100), nullable=False),
        sa.Column("motivo", sa.String(250), nullable=True),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "inventario_recepciones",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("referencia", sa.String(100), unique=True, nullable=False),
        sa.Column("proveedor_id", sa.Integer(), sa.ForeignKey("proveedores.id"), nullable=False),
        sa.Column("pedido_id", sa.Integer(), sa.ForeignKey("pedidos_proveedor.id"), nullable=True),
        sa.Column("factura", sa.String(60), nullable=False),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "inventario_lotes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recepcion_id", sa.Integer(), sa.ForeignKey("inventario_recepciones.id"), nullable=False),
        sa.Column("producto_id", sa.Integer(), sa.ForeignKey("productos.id"), nullable=False),
        sa.Column("lote", sa.String(60), nullable=False),
        sa.Column("caducidad", sa.Date(), nullable=True),
        sa.Column("ubicacion", sa.String(100), nullable=False),
        sa.Column("cantidad", sa.Numeric(15,3), nullable=False),
        sa.Column("costo", sa.Numeric(14,2), nullable=False),
    )
    op.create_table(
        "inventario_precios",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("producto_id", sa.Integer(), sa.ForeignKey("productos.id"), nullable=False),
        sa.Column("anterior", sa.Numeric(14,2), nullable=False),
        sa.Column("precio", sa.Numeric(14,2), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    )
    op.create_table(
        "inventario_alertas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("movimiento_id", sa.Integer(), sa.ForeignKey("inventario_movimientos.id"), unique=True, nullable=False),
        sa.Column("enviada", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    op.drop_table("inventario_alertas")
    op.drop_table("inventario_precios")
    op.drop_table("inventario_lotes")
    op.drop_table("inventario_recepciones")
    op.drop_table("inventario_movimientos")
    op.drop_table("productos")

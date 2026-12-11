"""Crear la tabla de proveedores."""

from alembic import op
import sqlalchemy as sa

revision = "3c710c765411"
down_revision = "e75f8f677aa1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "proveedores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("razon_social", sa.String(150), nullable=False),
        sa.Column("ruc", sa.String(13), nullable=False),
        sa.Column("persona_contacto", sa.String(100), nullable=False),
        sa.Column("telefono", sa.String(30), nullable=False),
        sa.Column("correo", sa.String(150), nullable=False),
        sa.Column("direccion", sa.String(250), nullable=False),
        sa.Column("condicion_pago", sa.Integer(), nullable=False),
        sa.Column("dias_entrega", sa.Integer(), nullable=False),
        sa.Column("productos_suministrados", sa.JSON(), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("ruc", name="uq_proveedores_ruc"),
        sa.CheckConstraint("length(ruc) = 13", name="ck_proveedores_ruc_longitud"),
        sa.CheckConstraint("condicion_pago IN (0, 8, 15, 30)", name="ck_proveedores_pago"),
        sa.CheckConstraint("dias_entrega >= 0", name="ck_proveedores_entrega"),
    )


def downgrade() -> None:
    op.drop_table("proveedores")

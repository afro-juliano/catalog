from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_product_images"
down_revision: str | Sequence[str] | None = "0001_initial_catalog_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "product_images",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("alt_text", sa.String(length=255), server_default=sa.text("''"), nullable=False),
        sa.Column("position", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("position >= 0", name="ck_product_images_position_non_negative"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "product_id",
            "storage_key",
            name="uq_product_images_product_storage_key",
        ),
    )
    op.create_index(
        "ix_product_images_product_id",
        "product_images",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        "ix_products_active_category_id",
        "products",
        ["active", "category_id"],
        unique=False,
    )
    op.create_index(
        "ix_products_active_price_cents",
        "products",
        ["active", "price_cents"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_products_active_price_cents", table_name="products")
    op.drop_index("ix_products_active_category_id", table_name="products")
    op.drop_index("ix_product_images_product_id", table_name="product_images")
    op.drop_table("product_images")

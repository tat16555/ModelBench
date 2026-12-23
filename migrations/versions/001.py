import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "datasets",
        sa.Column("revision", sa.String, primary_key=True),
        sa.Column("data", sa.JSON, nullable=False),
    )
    op.create_table(
        "runs",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("created", sa.String),
        sa.Column("status", sa.String),
        sa.Column("config", sa.JSON),
    )
    op.create_table(
        "results",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("run_id", sa.String, index=True),
        sa.Column("data", sa.JSON),
    )


def downgrade() -> None:
    for name in ["results", "runs", "datasets"]:
        op.drop_table(name)

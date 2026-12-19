"""Add driver live location columns for graceful fallback."""

from alembic import op
import sqlalchemy as sa

revision = "002_driver_location_columns"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add current_lat, current_lng, and last_location_at to driver_profiles."""
    op.add_column("driver_profiles", sa.Column("current_lat", sa.Float(), nullable=True))
    op.add_column("driver_profiles", sa.Column("current_lng", sa.Float(), nullable=True))
    op.add_column(
        "driver_profiles",
        sa.Column("last_location_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Remove live location columns from driver_profiles."""
    op.drop_column("driver_profiles", "last_location_at")
    op.drop_column("driver_profiles", "current_lng")
    op.drop_column("driver_profiles", "current_lat")

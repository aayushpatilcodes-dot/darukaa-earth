"""Applies Alembic migrations from code, for hosts without a start-up command."""

from pathlib import Path

from alembic import command
from alembic.config import Config


def upgrade_to_head(backend_dir: Path) -> None:
    config = Config()
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(config, "head")

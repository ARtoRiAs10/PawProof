"""Create database tables if they do not exist (demo/simple deployments).

For schema changes in a long-lived production database, generate a migration
with Alembic rather than relying on create_all.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import engine
from app.models import Base


def main() -> None:
    Base.metadata.create_all(engine)
    print("Database tables ready.")


if __name__ == "__main__":
    main()

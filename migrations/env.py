from alembic import context

from bench.storage import db, meta

with db.begin() as connection:
    context.configure(connection=connection, target_metadata=meta)
    context.run_migrations()

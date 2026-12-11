from alembic import context

from app.config import DATABASE_URL, DIRECT_DATABASE_URL, production_database
from app.database import Base, create_database
from sqlalchemy.engine import make_url

migration_url = DIRECT_DATABASE_URL or DATABASE_URL
target = make_url(migration_url)
if target.get_backend_name() == "postgresql" and (
    not DIRECT_DATABASE_URL or not production_database(migration_url)
    or (target.host or "").split(".")[0].endswith("-pooler")
):
    raise RuntimeError("PostgreSQL migrations require an explicit direct TLS connection.")
engine = create_database(migration_url)

if context.is_offline_mode():
    context.configure(url=engine.url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()

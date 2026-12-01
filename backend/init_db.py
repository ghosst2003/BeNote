"""Create tables and add fields to older installations without removing data.

Back up the database before upgrading. The statements are deliberately additive
and can be run again after an interrupted upgrade; do not run concurrently.
"""
from sqlalchemy import inspect, text
from app import Base, engine

# Use SQL types accepted by both supported database engines. On MySQL each ALTER
# commits implicitly; checking each column makes reruns safe after interruption.
ADDITIONS = {
    'users': {'language': 'VARCHAR(2) NULL', 'is_admin': 'BOOLEAN NOT NULL DEFAULT 0', 'is_disabled': 'BOOLEAN NOT NULL DEFAULT 0', 'email_verified': 'BOOLEAN NOT NULL DEFAULT 1'},
    'posts': {'is_hidden': 'BOOLEAN NOT NULL DEFAULT 0', 'is_deleted': 'BOOLEAN NOT NULL DEFAULT 0'},
}
with engine.begin() as connection:
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    for table, columns in ADDITIONS.items():
        if table not in tables:
            continue
        existing = {column['name'] for column in inspector.get_columns(table)}
        for name, definition in columns.items():
            if name not in existing:
                connection.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {definition}'))
                print(f'Added {table}.{name}')
Base.metadata.create_all(engine)
print('Database schema initialized or upgraded.')

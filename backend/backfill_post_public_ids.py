"""Backfill stable random post URL identifiers during a controlled maintenance window.

Back up first and stop all writers. Default mode is read-only. --apply is explicit:
DDL is committed by MySQL and each completed batch is independently durable. The
script may be rerun after interruption; it never replaces existing identifiers.
"""
import argparse
import re
import secrets

from sqlalchemy import func, inspect, select, text
from app import Post, PostPublicId, SessionLocal, engine


def main():
    parser = argparse.ArgumentParser(description='Inspect/backfill stable post URL identifiers. Stop all writers before applying.')
    parser.add_argument('--apply', action='store_true', help='Create the table if missing and backfill IDs; run only after a backup and stopping writers.')
    args = parser.parse_args()
    if not inspect(engine).has_table('posts'):
        raise SystemExit('Posts table is missing. No changes were made.')
    exists = inspect(engine).has_table('post_public_ids')
    if not args.apply:
        with SessionLocal() as db:
            total = db.scalar(select(func.count()).select_from(Post))
            missing = (db.scalar(select(func.count()).select_from(Post).where(
                ~select(PostPublicId.post_id).where(PostPublicId.post_id == Post.id).exists())) if exists else total)
        print(f'Read-only check: {total} posts; {missing} missing public identifiers.')
        return

    PostPublicId.__table__.create(engine, checkfirst=True)
    dialect = engine.dialect.name
    if dialect in {'mysql', 'mariadb'}:
        with engine.connect() as conn:
            for table in ('posts', 'post_public_ids'):
                engine_name = conn.scalar(text('SELECT ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :table'), {'table': table})
                if (engine_name or '').lower() != 'innodb':
                    raise SystemExit('Both posts and post_public_ids must use InnoDB; backfill stopped.')
    elif dialect != 'sqlite':
        raise SystemExit('Unsupported database; backfill stopped.')

    inserted = 0
    while True:
        with SessionLocal.begin() as db:
            missing = db.scalars(select(Post.id).where(
                ~select(PostPublicId.post_id).where(PostPublicId.post_id == Post.id).exists()
            ).order_by(Post.id).limit(500)).all()
            if not missing:
                break
            db.add_all([PostPublicId(post_id=post_id, public_id=secrets.token_hex(16)) for post_id in missing])
            inserted += len(missing)
    with SessionLocal() as db:
        missing_count = db.scalar(select(func.count()).select_from(Post).where(
            ~select(PostPublicId.post_id).where(PostPublicId.post_id == Post.id).exists()))
        malformed = any(not re.fullmatch(r'[0-9a-f]{32}', token or '') for token in db.scalars(select(PostPublicId.public_id)))
        orphaned = db.scalar(select(func.count()).select_from(PostPublicId).where(
            ~select(Post.id).where(Post.id == PostPublicId.post_id).exists()))
    if missing_count or malformed or orphaned:
        raise SystemExit('Verification failed; keep service stopped and investigate before deployment.')
    print(f'Backfill complete: {inserted} identifiers added; all posts verified.')


if __name__ == '__main__':
    main()

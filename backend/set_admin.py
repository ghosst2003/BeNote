"""Grant admin access to an existing account. Run on the trusted server only."""
from sqlalchemy import select
from app import SessionLocal, User

email = input('Existing account email: ').strip().lower()
with SessionLocal() as db:
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        raise SystemExit('Account not found. Register an account first.')
    if user.is_disabled:
        raise SystemExit('Account is disabled; restore it first.')
    user.is_admin = True
    db.commit()
    print('Administrator access granted.')

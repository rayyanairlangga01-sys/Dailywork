from app.db import Base,engine,SessionLocal
from app.models import User
from app.security import hash_password
from app.config import settings
Base.metadata.create_all(bind=engine)
db=SessionLocal()
email=settings.admin_email.lower()
if email and not db.query(User).filter_by(email=email).first():
    db.add(User(name="Daily work Admin",email=email,password_hash=hash_password("ChangeMe123!"),is_admin=True))
    db.commit()
    print("Seed admin created. Change password immediately; use normal login.")
else: print("No seed user created; configure ADMIN_EMAIL first.")
db.close()

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import Conflict, Unauthorized
from app.models import User
from app.security import hash_password, verify_password


class UserService:
    def __init__(self, db: Session):
        self.db = db

    def register(self,email:str,password:str):
        password_hash = hash_password(password)
        user = User(email=email,password_hash=password_hash)
        self.db.add(user)
        try:
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            raise Conflict("Email already exists") from e
        return user
    def authenticate(self,email:str,password:str):
        user = self.db.scalar(select(User).where(User.email==email))
        ok = verify_password(password,user.password_hash if user else None)
        if not user or not ok:
            raise Unauthorized("Invalid email or password")
        return user
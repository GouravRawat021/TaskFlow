import uuid
from datetime import datetime
from sqlalchemy import func,Boolean,DateTime,String
from sqlalchemy.orm import Mapped,mapped_column
from app.Database.base import base

class user(base):
    __tablename__ = "users"
    id : Mapped[uuid.UUID] = mapped_column(primary_key=True,default=uuid.uuid4)
    email : Mapped[str] = mapped_column(String(255),unique=True,index=True)
    hashed_password : Mapped[str] = mapped_column(String(255))
    full_name : Mapped[str] = mapped_column(String(100))
    is_active : Mapped[bool] = mapped_column(Boolean,default=True)
    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())

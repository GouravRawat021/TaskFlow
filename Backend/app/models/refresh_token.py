import uuid
from app.db.base import Base
from sqlalchemy.orm import Mapped,mapped_column
from datetime import datetime,date
from sqlalchemy import String,ForeignKey,DateTime,func,Text,Enum,Date,Index

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id:Mapped[uuid.UUID]=mapped_column(primary_key=True,default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id",ondelete="CASCADE"),primary_key=True,index=True) 
    token_hash:Mapped[str]=mapped_column(String(64),index=True,unique=True)
    family_id:Mapped[uuid.UUID]=mapped_column(index=True)
    expires_at : Mapped[datetime] = mapped_column(DateTime(timezone=True),nullable=False)
    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())
    revoked_at : Mapped[datetime] = mapped_column(DateTime(timezone=True),nullable=True)


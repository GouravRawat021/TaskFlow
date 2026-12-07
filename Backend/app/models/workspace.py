import uuid
from datetime import datetime
from sqlalchemy import func,DateTime,String,ForeignKey
from sqlalchemy.orm import Mapped,mapped_column
from app.Database.base import base

class Workspace(base):
    __tablename__ = "workspaces"
    id : Mapped[uuid.UUID] = mapped_column(primary_key=True,default=uuid.uuid4)
    name : Mapped[str] = mapped_column(String(100))
    owner_id : Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())
